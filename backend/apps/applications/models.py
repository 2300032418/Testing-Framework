from django.db import models
from django.contrib.auth.models import User

class Application(models.Model):
    """
    Target web application or microservice registered for performance load testing.
    Scoped strictly to the owning user.
    """
    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Maintenance', 'Maintenance'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='applications',
        help_text='The user who registered and owns this application.'
    )
    name = models.CharField(
        max_length=255,
        help_text='Descriptive name of the application or service.'
    )
    target_url = models.URLField(
        max_length=500,
        help_text='Target root or base API URL (e.g., https://api.service.io).'
    )
    description = models.TextField(
        blank=True,
        default='',
        help_text='Detailed context regarding the architecture or workload patterns.'
    )
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Active'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    @property
    def base_url(self):
        """Alias for target_url to support standardized architecture naming."""
        return self.target_url

    def __str__(self):
        return f"{self.name} ({self.target_url})"
