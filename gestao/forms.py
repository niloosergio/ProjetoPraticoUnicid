from django import forms

from .models import Cliente, Licenca


def campo_data():
    return forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})


class ClienteForm(forms.ModelForm):
    cnpj = forms.CharField(label="CNPJ", max_length=18)

    class Meta:
        model = Cliente
        fields = ["razao_social", "nome_fantasia", "cnpj", "email", "telefone", "ativo"]

    def clean_cnpj(self):
        return self.cleaned_data["cnpj"].translate(str.maketrans("", "", "./- "))


class LicencaForm(forms.ModelForm):
    class Meta:
        model = Licenca
        fields = [
            "cliente", "responsavel", "tipo", "numero", "orgao", "emissao",
            "vencimento", "prazo_renovacao", "dias_alerta", "observacoes",
        ]
        widgets = {name: campo_data() for name in ["emissao", "vencimento", "prazo_renovacao"]}
