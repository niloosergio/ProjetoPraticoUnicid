from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from .forms import ClienteForm, LicencaForm
from .models import Cliente, Licenca


class Clientes(LoginRequiredMixin, ListView):
    model = Cliente
    template_name = "gestao/clientes.html"


class CriarCliente(LoginRequiredMixin, CreateView):
    form_class = ClienteForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("clientes")
    extra_context = {"titulo": "Novo cliente"}


class EditarCliente(LoginRequiredMixin, UpdateView):
    model = Cliente
    form_class = ClienteForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("clientes")
    extra_context = {"titulo": "Editar cliente"}


class CriarLicenca(LoginRequiredMixin, CreateView):
    form_class = LicencaForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("dashboard")
    extra_context = {"titulo": "Cadastrar licença ou documento"}


class EditarLicenca(LoginRequiredMixin, UpdateView):
    model = Licenca
    form_class = LicencaForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("dashboard")
    extra_context = {"titulo": "Atualizar licença ou documento"}


@login_required
def dashboard(request):
    licencas = Licenca.objects.select_related("cliente", "responsavel")
    return render(request, "gestao/dashboard.html", {"licencas": licencas})
