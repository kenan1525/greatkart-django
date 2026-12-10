from django.contrib import admin

from .models import Capability, Certification, Opportunity, SourcingRequest, SubcontractorDocument, SubcontractorProfile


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


@admin.action(description="Mark as Verified (listing details reviewed) / Doğrulanmış işaretle")
def mark_verified(modeladmin, request, queryset):
    queryset.update(is_verified=True)


@admin.action(description="Remove Verified mark / Doğrulamayı kaldır")
def unmark_verified(modeladmin, request, queryset):
    queryset.update(is_verified=False)


@admin.register(SubcontractorProfile)
class SubcontractorProfileAdmin(admin.ModelAdmin):
    list_display = ("company_name", "country", "industry", "city", "status", "is_verified", "contact_email", "created_at")
    list_filter = ("status", "is_verified", "country", "industry", "export_control_declared", "eu_based", "capabilities", "certifications", "city")
    search_fields = ("company_name", "contact_email", "tax_number")
    filter_horizontal = ("capabilities", "certifications")
    inlines = [DocumentInline]
    actions = [approve, mark_verified, unmark_verified]


@admin.register(SourcingRequest)
class SourcingRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "company_name", "country", "category", "destination_country", "target_profile", "status", "created_at")
    list_filter = ("status", "category", "license_status", "country", "target_country", "target_industry")
    search_fields = ("reference", "company_name", "contact_email", "title")
    readonly_fields = ("reference", "created_at", "language", "user")
    raw_id_fields = ("target_profile",)
    date_hierarchy = "created_at"


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ("title", "source_type", "issuer", "country", "industry", "deadline", "is_published")
    list_filter = ("source_type", "is_published", "country", "industry")
    search_fields = ("title", "issuer", "summary")
    date_hierarchy = "deadline"
