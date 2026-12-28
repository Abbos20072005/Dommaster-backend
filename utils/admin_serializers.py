from rest_framework import serializers
from rest_framework.fields import empty
from rest_framework.utils import html


class RelationListSerializer(serializers.ListSerializer):
    """`many=True` of a relation (set it as `Meta.list_serializer_class`): a list of `{"id"}` / bare pks without
    repeats; multipart/form-data: `field=1&field=2`, an empty `field=` clears it."""

    def get_value(self, dictionary):
        if html.is_html_input(dictionary):
            if self.field_name not in dictionary:
                return empty
            return [value for value in dictionary.getlist(self.field_name) if value != ""]
        return super().get_value(dictionary)

    def to_internal_value(self, data):
        return list(dict.fromkeys(super().to_internal_value(data)))


class RelationSerializer(serializers.ModelSerializer):
    """Nested relation for admin serializers: renders the related object,
    on write accepts `{"id": <pk>}` (or a bare pk) and resolves it to the model instance."""
    id = serializers.IntegerField()

    def get_fields(self):
        fields = super().get_fields()
        for name, field in fields.items():
            if name != "id":
                field.read_only = True
        return fields

    def get_value(self, dictionary):
        # multipart/form-data: accept a bare pk (`parent=5`) besides `parent.id=5`
        if html.is_html_input(dictionary) and self.field_name in dictionary:
            return dictionary.get(self.field_name)
        return super().get_value(dictionary)

    def to_internal_value(self, data):
        pk = data.get("id") if isinstance(data, dict) else data
        try:
            return self.get_queryset().get(pk=int(pk))
        except (TypeError, ValueError):
            raise serializers.ValidationError({"id": "A valid integer is required."})
        except self.Meta.model.DoesNotExist:
            raise serializers.ValidationError({"id": f"Object with id={pk} does not exist."})

    def get_queryset(self):
        return self.Meta.model.objects.all()
