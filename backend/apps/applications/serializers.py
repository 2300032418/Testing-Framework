from urllib.parse import urlparse
from rest_framework import serializers
from .models import Application

class ApplicationSerializer(serializers.ModelSerializer):
    targetUrl = serializers.URLField(source='target_url')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = Application
        fields = ('id', 'name', 'targetUrl', 'description', 'status', 'createdAt', 'updatedAt')
        read_only_fields = ('id', 'createdAt', 'updatedAt')

    def validate_targetUrl(self, value):
        parsed = urlparse(value)
        if parsed.scheme not in ('http', 'https'):
            raise serializers.ValidationError("Target URL must begin with http:// or https://")
        if not parsed.netloc:
            raise serializers.ValidationError("Target URL must include a valid hostname.")
        return value
