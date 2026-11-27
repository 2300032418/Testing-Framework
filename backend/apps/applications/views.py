from rest_framework import generics, permissions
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
    Enforces user ownership check.
    """
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Strict user isolation: users cannot access or mutate applications of other users
        return Application.objects.filter(user=self.request.user)
