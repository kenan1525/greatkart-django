from django.contrib import admin

from .models import Capability, Certification, SourcingRequest, SubcontractorDocument, SubcontractorProfile


@admin.register(Capability)
class CapabilityAdmin(admin.ModelAdmin):
    list_display = ("name_tr", "name_en", "order", "is_active")
    prepopulated_fields = {"slug": ("name_en",)}


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "order")


class DocumentInline(admin.TabularInline):
    model = SubcontractorDocument
    extra = 0


@admin.action(description="Approve selected / Seçilenleri onayla")
def approve(modeladmin, request, queryset):
    queryset.update(status=SubcontractorProfile.Status.APPROVED)


@admin.register(SubcontractorProfile)
class SubcontractorProfileAdmin(admin.ModelAdmin):
    list_display = ("company_name", "city", "status", "contact_email", "created_at")
    list_filter = ("status", "capabilities", "certifications", "city")
    search_fields = ("company_name", "contact_email", "tax_number")
    filter_horizontal = ("capabilities", "certifications")
    inlines = [DocumentInline]
    actions = [approve]


@admin.register(SourcingRequest)
class SourcingRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "company_name", "country", "category", "destination_country", "status", "created_at")
    list_filter = ("status", "category", "license_status", "country")
    search_fields = ("reference", "company_name", "contact_email", "title")
    readonly_fields = ("reference", "created_at", "language", "user")
    date_hierarchy = "created_at"
