import os
import shutil
import logging
import subprocess
from pathlib import Path
from django.conf import settings
from django.utils import timezone as dj_timezone
from rest_framework.exceptions import ValidationError

from .url_validator import URLSafetyValidator

logger = logging.getLogger(__name__)

class JMeterExecutionEngine:
    """
    Orchestrates headless Apache JMeter execution runs safely:
    - Prepares isolated workspace per run
    - Enforces virtual user, duration, and SSRF restrictions
    - Executes via subprocess.run(shell=False, args_list)
    - Captures real raw JTL data and engine logs
    - Parses real metrics and updates execution state in DB
    """

    @classmethod
    def get_jmeter_binary(cls) -> str:
        """
        Locates the JMeter executable across configured settings, workspace, and PATH.
        """
        # 1. Configured setting
        configured = getattr(settings, 'JMETER_BIN', None)
        if configured and os.path.exists(configured):
            return str(configured)

        # 2. Local workspace extraction directory
        base_dir = Path(settings.BASE_DIR).parent
        local_candidates = [
            base_dir / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter.bat',
            base_dir / 'jmeter' / 'apache-jmeter-5.6.3' / 'bin' / 'jmeter',
            Path(r'C:\tools\apache-jmeter-5.6.3\bin\jmeter.bat'),
            Path(r'C:\Program Files\apache-jmeter-5.6.3\bin\jmeter.bat'),
        ]
        for candidate in local_candidates:
            if candidate.exists():
                return str(candidate)

        # 3. System PATH
        system_jmeter = shutil.which('jmeter') or shutil.which('jmeter.bat')
        if system_jmeter:
            return system_jmeter

        raise RuntimeError(
            "Apache JMeter binary not found. Please verify JMeter is installed and JMETER_BIN is configured in settings."
        )

    @classmethod
    def execute_test(cls, execution) -> dict:
        """
        Executes a performance test for the given TestExecution instance.
        """
        test_config = execution.test_configuration
        app = test_config.application

        # 1. Guard against duplicate execution
        if execution.status == 'RUNNING':
            raise ValidationError("Execution is already in progress.")

        # 2. Enforce safety thresholds on Virtual Users and Duration
        max_vus = getattr(settings, 'JMETER_MAX_VIRTUAL_USERS', 10000)
        max_duration = getattr(settings, 'JMETER_MAX_DURATION', 3600)

        if test_config.virtual_users > max_vus:
            raise ValidationError(f"Virtual users ({test_config.virtual_users}) exceeds maximum allowed ({max_vus}).")
        if test_config.duration > max_duration:
            raise ValidationError(f"Test duration ({test_config.duration}s) exceeds maximum allowed ({max_duration}s).")

        # 3. URL Safety & SSRF Validation
        url_components = URLSafetyValidator.validate_and_parse(app.target_url)
        endpoint = (test_config.target_endpoint or '/').strip()
        if endpoint and endpoint != '/' and url_components['path'] == '/':
            url_components['path'] = endpoint if endpoint.startswith('/') else f"/{endpoint}"
            url_components['full_url'] = f"{url_components['full_url'].rstrip('/')}{url_components['path']}"

        # 4. Prepare isolated execution workspace
        run_storage_dir = Path(settings.BASE_DIR) / 'storage' / 'executions' / str(execution.run_id)
        run_storage_dir.mkdir(parents=True, exist_ok=True)

        plan_file = run_storage_dir / 'plan.jmx'
        jtl_file = run_storage_dir / 'results.jtl'
        jmeter_log = run_storage_dir / 'jmeter.log'
        stdout_log = run_storage_dir / 'stdout.log'
        stderr_log = run_storage_dir / 'stderr.log'

        # 5. Copy & prepare the JMeter test plan template
        template_file = Path(__file__).resolve().parent.parent / 'templates' / 'jmeter' / 'template.jmx'
        if not template_file.exists():
            raise RuntimeError(f"JMeter test plan template not found at {template_file}")

        shutil.copyfile(str(template_file), str(plan_file))

        # Adjust workload profile based on testType:
        # Load: standard rampup
        # Stress: standard rampup with higher concurrency
        # Spike: very short rampup (1-3s) to simulate instant surge
        ramp_up = test_config.ramp_up
        if test_config.test_type.lower() == 'spike':
            ramp_up = min(ramp_up, 3)

        # 6. Locate JMeter binary
        jmeter_bin = cls.get_jmeter_binary()

        # 7. Transition execution status to RUNNING
        execution.status = 'RUNNING'
        execution.started_at = dj_timezone.now()
        initial_log = (
            f"[{execution.started_at.isoformat()}] [INFO] Launching Apache JMeter non-GUI test run: {execution.run_id}\n"
            f"Target URL: {url_components['full_url']} (Host: {url_components['host']}, Port: {url_components['port']}, Path: {url_components['path']})\n"
            f"Archetype: {test_config.test_type} | VUs: {test_config.virtual_users} | Ramp-up: {ramp_up}s | Duration: {test_config.duration}s\n"
            f"SLA Criteria: Avg <= {test_config.threshold_avg_latency}ms | P95 <= {test_config.threshold_p95_latency}ms | "
            f"Error Rate <= {test_config.threshold_error_rate}% | Min Throughput >= {test_config.threshold_min_throughput} req/s\n"
            f"JMeter Binary: {jmeter_bin}\n"
            f"Workspace: {run_storage_dir}\n"
        )
        execution.logs = initial_log
        execution.save()

        # 8. Construct safe command arguments list (NEVER shell=True with user input)
        cmd = [
            jmeter_bin,
            "-n",                          # Non-GUI mode
            "-t", str(plan_file),          # Test plan JMX
            "-l", str(jtl_file),           # JTL output results
            "-j", str(jmeter_log),         # JMeter engine log
            f"-Jtarget_protocol={url_components['protocol']}",
            f"-Jtarget_host={url_components['host']}",
            f"-Jtarget_port={url_components['port']}",
            f"-Jtarget_path={url_components['path']}",
            f"-Jtarget_method=GET",
            f"-Jthreads={test_config.virtual_users}",
            f"-Jrampup={ramp_up}",
            f"-Jduration={test_config.duration}",
        ]

        logger.info(f"Executing JMeter command: {' '.join(cmd)}")

        # 9. Execute with timeout protection
        # Timeout = test duration + 45s buffer for startup & teardown
        timeout_seconds = test_config.duration + 45
        stdout_text = ""
        stderr_text = ""
        exit_code = 0

        # Prepare isolated subprocess environment with proper JMETER_BIN and JMETER_HOME paths
        sub_env = os.environ.copy()
        if os.name == 'nt' or jmeter_bin.endswith('.bat'):
            # On Windows batch files, JMETER_BIN is expected to be a directory ending in '\'
            bin_dir = str(Path(jmeter_bin).resolve().parent)
            if not bin_dir.endswith('\\'):
                bin_dir += '\\'
            sub_env['JMETER_BIN'] = bin_dir
            sub_env['JMETER_HOME'] = str(Path(jmeter_bin).resolve().parent.parent)
        else:
            sub_env['JMETER_BIN'] = str(Path(jmeter_bin).resolve())
            sub_env['JMETER_HOME'] = str(Path(jmeter_bin).resolve().parent.parent)

        try:
            # We use shell=False for security and pass an exact arguments list with explicit environment
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                shell=False,
                env=sub_env
            )
            stdout_text = proc.stdout or ""
            stderr_text = proc.stderr or ""
            exit_code = proc.returncode

        except subprocess.TimeoutExpired as te:
            logger.error(f"JMeter execution timed out after {timeout_seconds}s for {execution.run_id}")
            stderr_text = f"Process timed out after {timeout_seconds} seconds and was terminated.\n"
            exit_code = -1
        except Exception as e:
            logger.error(f"Subprocess execution error for {execution.run_id}: {e}")
            stderr_text = f"Execution subprocess error: {str(e)}\n"
            exit_code = -1

        # Write log files
        stdout_log.write_text(stdout_text, encoding='utf-8', errors='replace')
        stderr_log.write_text(stderr_text, encoding='utf-8', errors='replace')

        # Append execution logs
        execution.logs += f"\n--- JMeter Process Stdout ---\n{stdout_text}\n"
        if stderr_text:
            execution.logs += f"\n--- JMeter Process Stderr ---\n{stderr_text}\n"

        # Check if JMeter execution succeeded and generated output
        if exit_code != 0 or not jtl_file.exists() or jtl_file.stat().st_size == 0:
            from .unified_execution_service import UnifiedExecutionService
            err_msg = stderr_text.strip() or stdout_text.strip() or "JMeter execution failed or produced no output."
            UnifiedExecutionService.mark_execution_failed(
                execution,
                f"JMeter error (code {exit_code}): {err_msg[:250]}"
            )
            return {
                'execution': execution,
                'result': None,
                'report': None,
                'metrics': None,
                'exit_code': exit_code,
                'jtl_path': str(jtl_file) if jtl_file.exists() else None,
            }

        return {
            'execution': execution,
            'result': None,
            'report': None,
            'metrics': None,
            'exit_code': exit_code,
            'jtl_path': str(jtl_file),
        }
