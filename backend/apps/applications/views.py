from rest_framework import generics, permissions, status
from rest_framework.response import Response
from .models import Application
from .serializers import ApplicationSerializer

class ApplicationListCreateView(generics.ListCreateAPIView):
    """
    List all applications owned by the authenticated user, or register a new target application.
    """
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Strict user isolation: users can only see their own applications
        return Application.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Bind the authenticated user as owner
        serializer.save(user=self.request.user)


class ApplicationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific application.
    Enforces user ownership check and safe deletion.
    """
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Strict user isolation: users cannot access or mutate applications of other users
        return Application.objects.filter(user=self.request.user)

    def perform_destroy(self, instance):
        # Safe deletion: check if active executions exist
        active_executions = instance.test_configurations.filter(executions__status='RUNNING').exists()
        if active_executions:
            raise permissions.exceptions.PermissionDenied(
                "Cannot delete application while active test executions are RUNNING."
            )
        instance.delete()
