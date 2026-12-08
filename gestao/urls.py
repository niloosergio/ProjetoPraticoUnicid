from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("clientes/", views.Clientes.as_view(), name="clientes"),
    path("clientes/novo/", views.CriarCliente.as_view(), name="criar_cliente"),
    path("clientes/<int:pk>/editar/", views.EditarCliente.as_view(), name="editar_cliente"),
    path("licencas/<int:pk>/", views.acompanhar, name="acompanhar"),
    path("licencas/nova/", views.CriarLicenca.as_view(), name="criar_licenca"),
    path("licencas/<int:pk>/editar/", views.EditarLicenca.as_view(), name="editar_licenca"),
]
