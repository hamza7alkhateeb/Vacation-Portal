from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("requests", views.LeaveRequestViewSet, basename="leave-request")
router.register("holidays", views.PublicHolidayViewSet, basename="holiday")
router.register("adjustments", views.BalanceAdjustmentViewSet, basename="adjustment")

urlpatterns = [
    path("types/", views.LeaveTypeListView.as_view(), name="leave-types"),
    path("balances/", views.MyBalanceListView.as_view(), name="my-balances"),
    path("calendar/", views.TeamCalendarView.as_view(), name="team-calendar"),
    *router.urls,
]
