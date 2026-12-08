import os
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .forms import ClienteForm, LicencaForm
from .models import Cliente, Historico, Licenca, Usuario
from .services import resumir_licencas


class SituacaoTests(SimpleTestCase):
    def test_limites_e_precedencia(self):
        licenca = Licenca(
            vencimento=date(2026, 12, 20),
            prazo_renovacao=date(2026, 12, 10),
            dias_alerta=5,
        )
        casos = [
            (4, Licenca.Situacao.VIGENTE),
            (5, Licenca.Situacao.ALERTA),
            (10, Licenca.Situacao.ALERTA),
            (11, Licenca.Situacao.EXPIRADA),
            (20, Licenca.Situacao.EXPIRADA),
            (21, Licenca.Situacao.VENCIDA),
        ]
        for dia, esperado in casos:
            with self.subTest(dia=dia):
                self.assertEqual(licenca.classificar(date(2026, 12, dia)), esperado)

    def test_sem_prazo_de_renovacao_e_com_antecedencia_zero(self):
        hoje = date(2026, 12, 20)
        licenca = Licenca(vencimento=hoje, dias_alerta=0)
        self.assertEqual(licenca.classificar(hoje - timedelta(days=1)), Licenca.Situacao.VIGENTE)
        self.assertEqual(licenca.classificar(hoje), Licenca.Situacao.ALERTA)
        self.assertEqual(licenca.classificar(hoje + timedelta(days=1)), Licenca.Situacao.VENCIDA)

    def test_totais_mantidos_quando_painel_filtra_situacao(self):
        hoje = date(2026, 12, 7)
        licencas = [
            Licenca(vencimento=date(2026, 12, 20), dias_alerta=5),
            Licenca(vencimento=date(2026, 12, 7), dias_alerta=5),
            Licenca(vencimento=date(2026, 12, 6), dias_alerta=5),
        ]
        linhas, totais = resumir_licencas(licencas, hoje, Licenca.Situacao.VENCIDA)
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0][1], Licenca.Situacao.VENCIDA)
        self.assertEqual(dict(totais), {
            "Vigente": 1,
            "Alerta": 1,
            "Expirada": 0,
            "Vencida": 1,
        })

    def test_configuracao_basica_de_protecao_de_sessao(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 1800)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)
        # O runner de testes Django força DEBUG=False após carregar as configurações.
        # A decisão de cookies Secure foi definida pelo modo de inicialização.
        secure_esperado = os.getenv("DJANGO_DEBUG") != "1"
        self.assertEqual(settings.SESSION_COOKIE_SECURE, secure_esperado)
        self.assertEqual(settings.CSRF_COOKIE_SECURE, secure_esperado)
        self.assertTrue(settings.SECURE_CONTENT_TYPE_NOSNIFF)
        self.assertEqual(settings.X_FRAME_OPTIONS, "DENY")


class FluxoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = Usuario.objects.create_user(email="analista@example.org", password="senha-de-teste")
        cls.empresa = Cliente.objects.create(razao_social="Empresa de teste", cnpj="12345678000190")
        cls.dados_licenca = {
            "cliente": cls.empresa.pk,
            "responsavel": cls.usuario.pk,
            "tipo": Licenca.Tipo.LICENCA,
            "numero": "LO-001",
            "orgao": "Órgão fictício",
            "emissao": "2026-01-01",
            "vencimento": "2026-12-20",
            "prazo_renovacao": "2026-12-10",
            "dias_alerta": 5,
        }

    def test_restringe_acesso_sem_login(self):
        for rota in ["dashboard", "clientes", "criar_cliente", "criar_licenca"]:
            with self.subTest(rota=rota):
                destino = reverse(rota)
                self.assertRedirects(self.client.get(destino), f"{reverse('login')}?next={destino}")

    def test_login_com_email_e_logout_por_post(self):
        resposta = self.client.post(reverse("login"), {
            "username": "ANALISTA@example.org",
            "password": "senha-de-teste",
        })
        self.assertRedirects(resposta, reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))

    def test_normaliza_cnpj_e_rejeita_duplicidade(self):
        form = ClienteForm({"razao_social": "Outra empresa", "cnpj": "12.345.678/0001-90"})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors.as_data()["cnpj"][0].code, "unique")

    def test_cadastra_e_edita_cliente(self):
        self.client.force_login(self.usuario)
        dados = {"razao_social": "Novo cliente", "cnpj": "22.222.222/0001-22", "ativo": "on"}
        self.assertRedirects(self.client.post(reverse("criar_cliente"), dados), reverse("clientes"))
        cliente = Cliente.objects.get(cnpj="22222222000122")
        dados["nome_fantasia"] = "Fantasia"
        url = reverse("editar_cliente", args=[cliente.pk])
        self.assertRedirects(self.client.post(url, dados), reverse("clientes"))
        cliente.refresh_from_db()
        self.assertEqual(cliente.nome_fantasia, "Fantasia")

    def test_rejeita_renovacao_posterior_ao_vencimento(self):
        form = LicencaForm({**self.dados_licenca, "prazo_renovacao": "2026-12-21"})
        self.assertFalse(form.is_valid())
        self.assertIn("prazo_renovacao", form.errors)

    @patch("gestao.views.timezone.localdate", return_value=date(2026, 12, 7))
    def test_indicadores_clicaveis_preservam_filtros_e_listam_documentos(self, data_local):
        self.client.force_login(self.usuario)
        base = {
            "cliente": self.empresa,
            "responsavel": self.usuario,
            "tipo": Licenca.Tipo.LICENCA,
            "orgao": "Órgão fictício",
            "emissao": date(2026, 1, 1),
            "dias_alerta": 5,
        }
        Licenca.objects.create(**base, numero="LO-ALERTA-001", vencimento=date(2026, 12, 10))
        Licenca.objects.create(**base, numero="LO-VENCIDA-002", vencimento=date(2026, 12, 6))

        resposta = self.client.get(reverse("dashboard"), {"cliente": self.empresa.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "O prazo de renovação já passou")
        self.assertContains(resposta, "Ver documentos", count=4)
        indicadores = {item["valor"]: item for item in resposta.context["indicadores"]}
        self.assertEqual(len(indicadores), 4)
        url_vencidas = indicadores[Licenca.Situacao.VENCIDA]["url"]
        parametros = parse_qs(urlsplit(url_vencidas).query)
        self.assertEqual(parametros["situacao"], ["vencida"])
        self.assertEqual(parametros["cliente"], [str(self.empresa.pk)])

        resultado = self.client.get(url_vencidas)
        self.assertContains(resultado, "LO-VENCIDA-002")
        self.assertNotContains(resultado, "LO-ALERTA-001")
        self.assertContains(resultado, 'aria-current="true"')
        self.assertEqual(dict(resultado.context["totais"])["Vencida"], 1)
        self.assertEqual(dict(resultado.context["totais"])["Alerta"], 1)

    def test_campos_de_prazo_tem_instrucoes_para_usuario(self):
        self.client.force_login(self.usuario)
        resposta = self.client.get(reverse("criar_licenca"))
        self.assertContains(resposta, "Data final da validade da licença ou documento.")
        self.assertContains(resposta, "Data limite para iniciar ou solicitar a renovação")
        self.assertContains(resposta, "Quantidade de dias de antecedência")

    @patch("gestao.views.timezone.localdate", return_value=date(2026, 12, 7))
    def test_cadastro_filtros_e_historico(self, data_local):
        self.client.force_login(self.usuario)
        self.assertRedirects(
            self.client.post(reverse("criar_licenca"), self.dados_licenca),
            reverse("dashboard"),
        )
        licenca = Licenca.objects.get(numero="LO-001")
        url_edicao = reverse("editar_licenca", args=[licenca.pk])
        self.assertRedirects(
            self.client.post(url_edicao, {**self.dados_licenca, "orgao": "Outro órgão"}),
            reverse("dashboard"),
        )

        url_historico = reverse("acompanhar", args=[licenca.pk])
        self.assertRedirects(self.client.post(url_historico, {
            "acao": Historico.Acao.PROTOCOLO,
            "descricao": "Renovação protocolada.",
            "protocolo": "ABC-001",
            "proximo_prazo": "2026-12-10",
        }), url_historico)
        self.assertEqual(list(licenca.historico.values_list("acao", flat=True)), [
            Historico.Acao.PROTOCOLO, Historico.Acao.ATUALIZACAO, Historico.Acao.CADASTRO,
        ])
        evento = licenca.historico.first()
        self.assertEqual(evento.usuario, self.usuario)
        self.assertEqual(evento.situacao, Licenca.Situacao.ALERTA)
        self.assertContains(self.client.get(url_historico), "ABC-001")

        painel = reverse("dashboard")
        resultado = self.client.get(painel, {
            "cliente": self.empresa.pk,
            "tipo": Licenca.Tipo.LICENCA,
            "responsavel": self.usuario.pk,
            "documento": "lo-001",
            "situacao": Licenca.Situacao.ALERTA,
        })
        self.assertContains(resultado, "LO-001")
        self.assertEqual(dict(resultado.context["totais"])["Alerta"], 1)
        self.assertNotContains(
            self.client.get(painel, {"situacao": Licenca.Situacao.VENCIDA}), "LO-001"
        )
