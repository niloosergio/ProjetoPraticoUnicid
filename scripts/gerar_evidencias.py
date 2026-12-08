"""Executa o MVP real e captura três evidências com dados inteiramente fictícios.

Uso: DJANGO_DEBUG=1 python scripts/gerar_evidencias.py
Requer migrações executadas e Playwright Chromium instalado.
"""
import json
import os
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.utils import timezone
from playwright.sync_api import sync_playwright
from gestao.models import Cliente, Historico, Licenca, Usuario

SAIDA = BASE / "evidencias"
SAIDA.mkdir(exist_ok=True)
HOJE = timezone.localdate()
URL = "http://127.0.0.1:8000"
SENHA_DEMO = "Demo-Somente-Dados-Ficticios-2026!"


def preparar_base():
    usuario, novo = Usuario.objects.get_or_create(
        email="demo@example.org",
        defaults={"first_name": "Operador", "last_name": "Exemplo", "is_active": True},
    )
    if novo:
        usuario.set_password(SENHA_DEMO)
        usuario.save(update_fields=["password"])
    cliente, _ = Cliente.objects.get_or_create(
        cnpj="00000000000001",
        defaults={"razao_social": "Empresa Exemplo Alfa", "nome_fantasia": "Exemplo Alfa"},
    )
    outros = [
        ("00000000000002", "Empresa Exemplo Beta"),
        ("00000000000003", "Empresa Exemplo Gama"),
        ("00000000000004", "Empresa Exemplo Delta"),
    ]
    empresas = [cliente]
    for cnpj, nome in outros:
        empresa, _ = Cliente.objects.get_or_create(
            cnpj=cnpj, defaults={"razao_social": nome},
        )
        empresas.append(empresa)
    exemplos = [
        ("LO-EXEMPLO-001", empresas[0], HOJE + timedelta(days=15),
         HOJE + timedelta(days=15), 30, "Órgão ambiental fictício"),
        ("CAD-EXEMPLO-002", empresas[1], HOJE + timedelta(days=140),
         None, 30, "Órgão ambiental fictício"),
        ("CERT-EXEMPLO-003", empresas[2], HOJE + timedelta(days=20),
         HOJE - timedelta(days=5), 10, "Órgão certificador fictício"),
        ("DOC-EXEMPLO-004", empresas[3], HOJE - timedelta(days=2),
         None, 30, "Órgão ambiental fictício"),
    ]
    licenca_alerta = None
    for i, (numero, empresa, vence, renovacao, dias, orgao) in enumerate(exemplos):
        licenca, _ = Licenca.objects.get_or_create(
            numero=numero, cliente=empresa,
            defaults={
                "responsavel": usuario,
                "tipo": Licenca.Tipo.LICENCA if i in (0, 1) else Licenca.Tipo.DOCUMENTO,
                "orgao": orgao,
                "emissao": HOJE - timedelta(days=180),
                "vencimento": vence,
                "prazo_renovacao": renovacao,
                "dias_alerta": dias,
                "observacoes": "Registro criado exclusivamente para demonstração acadêmica.",
            },
        )
        if i == 0:
            licenca_alerta = licenca
    if not Historico.objects.filter(licenca=licenca_alerta).exists():
        Historico.objects.create(
            licenca=licenca_alerta,
            usuario=usuario,
            acao=Historico.Acao.COMUNICACAO,
            descricao="Cliente fictício comunicado sobre o prazo de renovação.",
            situacao=licenca_alerta.situacao,
            proximo_prazo=HOJE + timedelta(days=4),
        )
        Historico.objects.create(
            licenca=licenca_alerta,
            usuario=usuario,
            acao=Historico.Acao.PROTOCOLO,
            descricao="Protocolo de demonstração inserido para o teste do histórico.",
            protocolo="PROTOCOLO-FICTICIO-001",
            situacao=licenca_alerta.situacao,
            proximo_prazo=HOJE + timedelta(days=7),
        )
    return licenca_alerta.pk


def aguardar_servidor(processo):
    for _ in range(80):
        if processo.poll() is not None:
            raise RuntimeError("Servidor Django encerrou antes de iniciar.")
        try:
            with urlopen(URL + "/entrar/", timeout=2) as resposta:
                if resposta.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(0.5)
    raise RuntimeError("Django não iniciou dentro do prazo.")


def capturar(pk):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            locale="pt-BR",
        )
        page = context.new_page()
        page.goto(URL + "/entrar/", wait_until="networkidle")
        page.locator('input[name="username"]').fill("demo@example.org")
        page.locator('input[name="password"]').fill(SENHA_DEMO)
        page.get_by_role("button", name="Entrar").click()
        page.wait_for_url(URL + "/")
        page.locator("h1").get_by_text("Painel de licenças e documentos").wait_for()
        page.screenshot(path=str(SAIDA / "Captura_01_Dashboard_MVP.png"), full_page=True)

        # Comprova a navegação pelo indicador e a listagem filtrada.
        page.locator('a.indicador-link[href*="situacao=vencida"]').click()
        page.wait_for_url("**?situacao=vencida")
        assert page.locator("tbody tr").count() == 1
        assert "DOC-EXEMPLO-004" in page.locator("tbody").inner_text()
        page.locator("#ajuda-situacoes summary").click()
        assert page.get_by_text(
            "O prazo de renovação já passou, mas a validade do documento ainda não terminou."
        ).is_visible()
        page.screenshot(path=str(SAIDA / "Captura_04_Melhoria_Filtro_Indicadores.png"), full_page=True)

        page.goto(URL + f"/licencas/{pk}/", wait_until="networkidle")
        assert page.get_by_text("PROTOCOLO-FICTICIO-001").count() > 0
        page.screenshot(path=str(SAIDA / "Captura_02_Historico_MVP.png"), full_page=True)

        # Comprova os textos de orientação em formulário renderizado pelo Django.
        page.goto(URL + "/licencas/nova/", wait_until="networkidle")
        assert page.get_by_text("Data final da validade da licença ou documento.").is_visible()
        assert page.get_by_text("Data limite para iniciar ou solicitar a renovação", exact=False).is_visible()
        page.screenshot(path=str(SAIDA / "Captura_05_Melhoria_Orientacoes_Cadastro.png"), full_page=True)

        page.goto(URL + "/", wait_until="networkidle")
        botao = page.get_by_role("button", name="Ativar alto contraste")
        botao.click()
        assert page.locator("html").evaluate(
            "(node) => node.classList.contains('contraste-ativo')"
        )
        assert page.get_by_role("button", name="Desativar alto contraste").get_attribute("aria-pressed") == "true"
        assert page.get_by_text("Modo de alto contraste ativado para facilitar a leitura.").is_visible()
        page.screenshot(path=str(SAIDA / "Captura_03_Acessibilidade_Alto_Contraste_MVP.png"), full_page=True)

        (SAIDA / "verificacao.json").write_text(
            json.dumps({
                "origem": "Aplicação Django real, executada no GitHub Actions",
                "dados": "Inteiramente fictícios, inseridos via Django ORM",
                "dashboard_exibido": True,
                "historico_exibido": True,
                "cartao_vencida_navegado_e_filtrado": True,
                "explicacao_de_situacoes_exibida": True,
                "orientacoes_de_cadastro_exibidas": True,
                "modo_alto_contraste_acionado": True,
                "aria_pressed": True,
                "data_execucao": timezone.now().isoformat(),
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        browser.close()


def main():
    pk = preparar_base()
    processo = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", "127.0.0.1:8000", "--noreload"],
        cwd=BASE, env=os.environ.copy(),
        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    try:
        aguardar_servidor(processo)
        capturar(pk)
        print("Evidências capturadas da aplicação em funcionamento:")
        for arquivo in SAIDA.glob("*.png"):
            print(arquivo.name)
    finally:
        processo.terminate()
        try:
            processo.wait(timeout=5)
        except subprocess.TimeoutExpired:
            processo.kill()


if __name__ == "__main__":
    main()
