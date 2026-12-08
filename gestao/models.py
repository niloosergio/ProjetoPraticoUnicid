from datetime import timedelta

from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class UsuarioManager(BaseUserManager):
    def get_by_natural_key(self, email):
        return self.get(email=email.strip().lower())

    def create_user(self, email, password=None, **fields):
        if not email:
            raise ValueError("Informe o e-mail.")
        user = self.model(email=email.strip().lower(), **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **fields):
        fields.setdefault("is_staff", True)
        fields.setdefault("is_superuser", True)
        if fields["is_staff"] is not True or fields["is_superuser"] is not True:
            raise ValueError("O superusuário precisa de acesso administrativo.")
        return self.create_user(email, password, **fields)


class Usuario(AbstractUser):
    username = None
    email = models.EmailField("e-mail", unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UsuarioManager()

    def clean(self):
        super().clean()
        self.email = self.email.strip().lower()


class Cliente(models.Model):
    razao_social = models.CharField("razão social", max_length=200)
    nome_fantasia = models.CharField(max_length=200, blank=True)
    cnpj = models.CharField(
        "CNPJ", max_length=14, unique=True,
        validators=[RegexValidator(r"^[0-9]{14}\Z", "Informe os 14 dígitos do CNPJ.")],
    )
    email = models.EmailField("e-mail", blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["razao_social", "pk"]

    def __str__(self):
        return self.razao_social


class Licenca(models.Model):
    class Tipo(models.TextChoices):
        LICENCA = "licenca", "Licença"
        CERTIFICADO = "certificado", "Certificado"
        DOCUMENTO = "documento", "Documento"

    class Situacao(models.TextChoices):
        VIGENTE = "vigente", "Vigente"
        ALERTA = "alerta", "Alerta"
        EXPIRADA = "expirada", "Expirada"
        VENCIDA = "vencida", "Vencida"

    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, verbose_name="responsável"
    )
    tipo = models.CharField(choices=Tipo.choices, max_length=20)
    numero = models.CharField("número", max_length=80)
    orgao = models.CharField("órgão emissor", max_length=150)
    emissao = models.DateField("emissão")
    vencimento = models.DateField()
    prazo_renovacao = models.DateField("prazo de renovação", null=True, blank=True)
    dias_alerta = models.PositiveSmallIntegerField("dias de alerta", default=30)
    observacoes = models.TextField("observações", blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["vencimento", "pk"]
        verbose_name = "licença"

    def clean(self):
        super().clean()
        if self.emissao and self.vencimento and self.vencimento < self.emissao:
            raise ValidationError({"vencimento": "O vencimento antecede a emissão."})
        if self.prazo_renovacao and self.vencimento and self.prazo_renovacao > self.vencimento:
            raise ValidationError({"prazo_renovacao": "O prazo deve ser até o vencimento."})

    def classificar(self, hoje):
        if hoje > self.vencimento:
            return self.Situacao.VENCIDA
        if self.prazo_renovacao and hoje > self.prazo_renovacao:
            return self.Situacao.EXPIRADA
        prazo = self.prazo_renovacao or self.vencimento
        if prazo - hoje <= timedelta(days=self.dias_alerta):
            return self.Situacao.ALERTA
        return self.Situacao.VIGENTE

    @property
    def situacao(self):
        return self.classificar(timezone.localdate())

    def __str__(self):
        return f"{self.get_tipo_display()} {self.numero}"


class Historico(models.Model):
    class Acao(models.TextChoices):
        CADASTRO = "cadastro", "Cadastro"
        ATUALIZACAO = "atualizacao", "Atualização"
        COMUNICACAO = "comunicacao", "Comunicação"
        ORCAMENTO = "orcamento", "Orçamento"
        SOLICITACAO = "solicitacao", "Solicitação"
        PROTOCOLO = "protocolo", "Protocolo"
        ANDAMENTO = "andamento", "Andamento"

    licenca = models.ForeignKey(Licenca, on_delete=models.PROTECT, related_name="historico")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    registrado_em = models.DateTimeField(auto_now_add=True)
    acao = models.CharField("ação", max_length=20, choices=Acao.choices)
    descricao = models.TextField("descrição")
    protocolo = models.CharField(max_length=80, blank=True)
    situacao = models.CharField("situação", max_length=12, choices=Licenca.Situacao.choices)
    proximo_prazo = models.DateField("próximo prazo", blank=True, null=True)

    class Meta:
        ordering = ["-registrado_em", "-pk"]
