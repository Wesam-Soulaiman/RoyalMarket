from django.urls import path

from apps.access_control.api.views import (
    EmployeeDetailView,
    EmployeeListView,
    EmployeeRoleDetailView,
    EmployeeRoleListCreateView,
    EmployeeStatusView,
    PermissionListView,
    RoleCopyView,
    RoleDetailView,
    RoleListCreateView,
    RolePermissionsView,
    RoleStatusView,
)

app_name = "access-control-api"

urlpatterns = [
    path("permissions/", PermissionListView.as_view(), name="permission-list"),
    path("roles/", RoleListCreateView.as_view(), name="role-list"),
    path("roles/<uuid:role_id>/", RoleDetailView.as_view(), name="role-detail"),
    path(
        "roles/<uuid:role_id>/permissions/",
        RolePermissionsView.as_view(),
        name="role-permissions",
    ),
    path(
        "roles/<uuid:role_id>/status/",
        RoleStatusView.as_view(),
        name="role-status",
    ),
    path(
        "roles/<uuid:role_id>/copy/",
        RoleCopyView.as_view(),
        name="role-copy",
    ),
    path("employees/", EmployeeListView.as_view(), name="employee-list"),
    path(
        "employees/<uuid:employee_id>/",
        EmployeeDetailView.as_view(),
        name="employee-detail",
    ),
    path(
        "employees/<uuid:employee_id>/status/",
        EmployeeStatusView.as_view(),
        name="employee-status",
    ),
    path(
        "employees/<uuid:employee_id>/roles/",
        EmployeeRoleListCreateView.as_view(),
        name="employee-role-list",
    ),
    path(
        "employees/<uuid:employee_id>/roles/<uuid:assignment_id>/",
        EmployeeRoleDetailView.as_view(),
        name="employee-role-detail",
    ),
]
