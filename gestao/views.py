from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, ListView, UpdateView

from .forms import ClienteForm, FiltroLicencas, HistoricoForm, LicencaForm
from .models import Cliente, Historico, Licenca
from .services import resumir_licencas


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


class RegistrarAlteracaoLicenca:
    @transaction.atomic
    def form_valid(self, form):
        cadastro = form.instance.pk is None
        alteracoes = ", ".join(form.fields[name].label for name in form.changed_data)
        resposta = super().form_valid(form)
        if cadastro or alteracoes:
            Historico.objects.create(
                licenca=self.object,
                usuario=self.request.user,
                acao=Historico.Acao.CADASTRO if cadastro else Historico.Acao.ATUALIZACAO,
                descricao="Documento cadastrado." if cadastro else f"Campos atualizados: {alteracoes}.",
                situacao=self.object.situacao,
            )
        return resposta


class CriarLicenca(LoginRequiredMixin, RegistrarAlteracaoLicenca, CreateView):
    form_class = LicencaForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("dashboard")
    extra_context = {"titulo": "Cadastrar licença ou documento"}


class EditarLicenca(LoginRequiredMixin, RegistrarAlteracaoLicenca, UpdateView):
    model = Licenca
    form_class = LicencaForm
    template_name = "gestao/form.html"
    success_url = reverse_lazy("dashboard")
    extra_context = {"titulo": "Atualizar licença ou documento"}


@login_required
def dashboard(request):
    filtro = FiltroLicencas(request.GET)
    licencas = Licenca.objects.select_related("cliente", "responsavel")
    situacao = ""
    if filtro.is_valid():
        dados = filtro.cleaned_data
        for campo in ("cliente", "responsavel", "tipo"):
            if dados[campo]:
                licencas = licencas.filter(**{campo: dados[campo]})
        if dados["documento"]:
            licencas = licencas.filter(numero__icontains=dados["documento"])
        situacao = dados["situacao"]

    linhas, totais = resumir_licencas(licencas, timezone.localdate(), situacao)

    # Cada indicador aponta para o mesmo painel, preservando os demais filtros.
    indicadores = []
    for estado, (rotulo, total) in zip(Licenca.Situacao, totais):
        parametros = request.GET.copy()
        parametros["situacao"] = estado.value
        indicadores.append({
            "valor": estado.value,
            "rotulo": rotulo,
            "total": total,
            "url": f"{request.path}?{parametros.urlencode()}",
            "selecionado": situacao == estado.value,
        })

    return render(request, "gestao/dashboard.html", {
        "filtro": filtro,
        "linhas": linhas,
        "totais": totais,
        "indicadores": indicadores,
    })


@login_required
def acompanhar(request, pk):
    licenca = get_object_or_404(Licenca.objects.select_related("cliente", "responsavel"), pk=pk)
    form = HistoricoForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        evento = form.save(commit=False)
        evento.licenca = licenca
        evento.usuario = request.user
        evento.situacao = licenca.situacao
        evento.save()
        return redirect("acompanhar", pk=licenca.pk)

    return render(request, "gestao/acompanhar.html", {
        "licenca": licenca,
        "eventos": licenca.historico.select_related("usuario"),
        "form": form,
    })
