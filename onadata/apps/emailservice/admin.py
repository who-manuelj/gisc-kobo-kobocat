from django.contrib import admin

from onadata.apps.emailservice.models import EmailDispatchLog


@admin.register(EmailDispatchLog)
class EmailDispatchLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "asset_uid", "subject", "outcome", "attempts")
    list_filter = ("outcome", "asset_uid")
    search_fields = ("subject", "asset_uid", "error")
    readonly_fields = [f.name for f in EmailDispatchLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
