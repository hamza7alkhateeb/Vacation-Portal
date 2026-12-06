from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsHRAdmin, IsHRAdminOrReadOnly, is_hr_admin

from .models import BalanceAdjustment, LeaveRequest, LeaveType, PublicHoliday
from .serializers import (
    BalanceAdjustmentSerializer,
    BalanceSerializer,
    CalendarEntrySerializer,
    CommentSerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
    PublicHolidaySerializer,
)
from .services import (
    TransitionNotAllowed,
    adjust_balance,
    balance_breakdown,
    draft_days,
    team_requests,
    transition,
    visible_requests,
    weekend_days,
)

Status = LeaveRequest.Status


class LeaveTypeListView(ListAPIView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    pagination_class = None  # small fixed reference list (3 types), used to fill dropdowns


def _year_param(request):
    """?year= as an int (2000–2100); defaults to the current year (BR-70: calendar dates)."""
    year = request.query_params.get("year")
    if year is None or year == "":
        return timezone.localdate().year
    try:
        year = int(year)
    except ValueError:
        raise ValidationError({"year": "Must be a year, e.g. 2026."})
    if not 2000 <= year <= 2100:
        raise ValidationError({"year": "Must be between 2000 and 2100."})
    return year


def _date_param(request, name):
    value = request.query_params.get(name)
    if not value:
        raise ValidationError({name: "Required, as YYYY-MM-DD."})
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError({name: "Must be a date as YYYY-MM-DD."})


class MyBalanceListView(APIView):
    """Balances for one year (BR-10).

    Everyone sees their own (§2). HR Admin may pass ?user=<id> to see anyone's (§2: adjust balances).
    """

    def get(self, request):
        year = _year_param(request)
        user = request.user
        user_id = request.query_params.get("user")
        if user_id and str(user_id) != str(request.user.pk):
            if not is_hr_admin(request.user):
                raise PermissionDenied("Only HR Admins can view other users' balances.")
            try:
                user = get_user_model().objects.get(pk=int(user_id))
            except (ValueError, get_user_model().DoesNotExist):
                raise NotFound("User not found.")

        rows = []
        for leave_type in LeaveType.objects.all():
            breakdown = balance_breakdown(user, leave_type, year)
            if breakdown is not None:  # Unpaid has no balance
                rows.append({"leave_type": leave_type, "year": year, **breakdown})
        return Response(BalanceSerializer(rows, many=True).data)


class PublicHolidayViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """GET ?year= — everyone (excluded from working days, BR-22).
    POST — HR Admin only (BR-80). No update or delete: holidays are not changed afterwards (BR-81).
    """

    serializer_class = PublicHolidaySerializer
    permission_classes = [IsHRAdminOrReadOnly]

    def get_queryset(self):
        qs = PublicHoliday.objects.all()
        if "year" in self.request.query_params:
            qs = qs.filter(date__year=_year_param(self.request))
        return qs


class BalanceAdjustmentViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """HR Admin only (§2, BR-54). Append-only: no update or delete.

    GET  ?user=&year=&leave_type=   adjustment log, newest first
    POST {user, leave_type, year, amount, reason}
    """

    serializer_class = BalanceAdjustmentSerializer
    permission_classes = [IsHRAdmin]

    def get_queryset(self):
        qs = BalanceAdjustment.objects.select_related("user", "leave_type", "created_by")
        params = self.request.query_params
        for param, field in (("user", "user_id"), ("leave_type", "leave_type_id")):
            if params.get(param):
                try:
                    qs = qs.filter(**{field: int(params[param])})
                except ValueError:
                    raise ValidationError({param: "Must be an id."})
        if params.get("year"):
            qs = qs.filter(year=_year_param(self.request))
        return qs

    def perform_create(self, serializer):
        data = serializer.validated_data
        try:
            serializer.instance = adjust_balance(
                user=data["user"],
                leave_type=data["leave_type"],
                year=data["year"],
                amount=data["amount"],
                reason=data["reason"],
                actor=self.request.user,
            )
        except DjangoValidationError as exc:
            raise _drf_validation_error(exc)


class TeamCalendarView(APIView):
    """Team calendar (§11). GET ?start=YYYY-MM-DD&end=YYYY-MM-DD[&team=<id>]

    BR-90: Approved leave only. BR-91: Employees/Managers see their own team, HR Admin everyone
    (optionally filtered by team). BR-92: leave type included, reason never.
    Also returns holidays and weekend days in the range so the UI can shade them (BR-21, BR-22).
    """

    MAX_DAYS = 92

    def get(self, request):
        start, end = _date_param(request, "start"), _date_param(request, "end")
        if start > end:
            raise ValidationError({"end": "Must be on or after start."})
        if (end - start).days >= self.MAX_DAYS:
            raise ValidationError({"end": f"Range can be at most {self.MAX_DAYS} days."})

        entries = LeaveRequest.objects.filter(
            status=Status.APPROVED, start_date__lte=end, end_date__gte=start
        ).select_related("owner__team", "leave_type")
        user = request.user
        if not is_hr_admin(user):
            entries = entries.filter(owner__team_id=user.team_id) if user.team_id else entries.none()
        team = request.query_params.get("team")
        if team:
            try:
                entries = entries.filter(owner__team_id=int(team))
            except ValueError:
                raise ValidationError({"team": "Must be an id."})
        entries = entries.order_by("owner__first_name", "owner__username", "start_date")

        holidays = PublicHoliday.objects.filter(date__range=(start, end))
        return Response(
            {
                "start": start,
                "end": end,
                # Python weekday numbers (Mon=0 … Sun=6), from settings (BR-21).
                "weekend_days": sorted(weekend_days()),
                "holidays": PublicHolidaySerializer(holidays, many=True).data,
                "entries": CalendarEntrySerializer(entries, many=True, context={"request": request}).data,
            }
        )


class Conflict(APIException):
    """The request is in a state that doesn't allow this change (BR-40/41/42/45)."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


def _drf_validation_error(exc):
    """Django ValidationError → DRF 400 as {field: [{message, code}]}, keeping the BR codes."""

    def items(errors):
        return [{"message": e.messages[0], "code": e.code} for e in errors]

    if hasattr(exc, "error_dict"):
        return ValidationError({field: items(errs) for field, errs in exc.error_dict.items()})
    return ValidationError({"non_field_errors": items(exc.error_list)})


class LeaveRequestViewSet(viewsets.ModelViewSet):
    """Leave requests (§6, §8). Permissions are enforced here and in services (BR-05).

    GET    /requests/?scope=mine|team&status=…&page=…&page_size=…
                                                  own requests (default) or team requests, paginated
    POST   /requests/                             create a Draft
    PATCH  /requests/{id}/                        edit own Draft (BR-42)
    DELETE /requests/{id}/                        delete own Draft (BR-42)
    POST   /requests/{id}/submit|approve|reject|cancel/   {comment}
    """

    serializer_class = LeaveRequestSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if self.action == "list":
            scope = self.request.query_params.get("scope", "mine")
            if scope == "mine":
                qs = LeaveRequest.objects.filter(owner=user)
            elif scope == "team":
                try:
                    qs = team_requests(user)
                except DjangoPermissionDenied as exc:
                    raise PermissionDenied(str(exc))
            else:
                raise ValidationError({"scope": "Must be 'mine' or 'team'."})
            status_filter = self.request.query_params.get("status")
            if status_filter:
                if status_filter not in Status.values:
                    raise ValidationError({"status": f"Must be one of {', '.join(Status.values)}."})
                qs = qs.filter(status=status_filter)
        else:
            # Anything the user can't see is a 404, not a 403, so ids don't leak.
            qs = visible_requests(user)
        return qs.select_related("owner__team", "leave_type").prefetch_related("transitions__actor")

    # --- Drafts (BR-42) ----------------------------------------------------

    def _check_own_draft(self, leave_request):
        if leave_request.owner_id != self.request.user.pk:
            raise PermissionDenied("Only the owner can change this request.")
        if leave_request.status != Status.DRAFT:
            raise Conflict("Only drafts can be edited or deleted; cancel and create a new request instead (BR-42).")

    def perform_create(self, serializer):
        instance = serializer.save(owner=self.request.user, status=Status.DRAFT)
        instance.days = draft_days(instance)
        instance.save(update_fields=["days"])

    def perform_update(self, serializer):
        self._check_own_draft(serializer.instance)
        instance = serializer.save()
        instance.days = draft_days(instance)
        instance.save(update_fields=["days"])

    def perform_destroy(self, instance):
        self._check_own_draft(instance)
        instance.delete()

    # --- Lifecycle (§6) ----------------------------------------------------

    def _transition(self, request, to_status):
        leave_request = self.get_object()
        body = CommentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            transition(leave_request, to_status, request.user, body.validated_data["comment"])
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))
        except TransitionNotAllowed as exc:
            raise Conflict({"detail": str(exc), "code": exc.code})
        except DjangoValidationError as exc:
            raise _drf_validation_error(exc)  # BR-65: request is unchanged
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        return self._transition(request, Status.PENDING)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._transition(request, Status.APPROVED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._transition(request, Status.REJECTED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._transition(request, Status.CANCELLED)
