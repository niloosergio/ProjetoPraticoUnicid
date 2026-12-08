from django import forms

from .models import Cliente, Historico, Licenca, Usuario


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
        help_texts = {
            "vencimento": "Data final da validade da licença ou documento.",
            "prazo_renovacao": (
                "Data limite para iniciar ou solicitar a renovação, "
                "quando aplicável. Deve ser igual ou anterior ao vencimento."
            ),
            "dias_alerta": (
                "Quantidade de dias de antecedência para sinalizar o prazo "
                "de renovação ou, se não houver, o vencimento."
            ),
        }


class FiltroLicencas(forms.Form):
    cliente = forms.ModelChoiceField(queryset=Cliente.objects.all(), required=False)
    documento = forms.CharField(required=False, max_length=80)
    tipo = forms.ChoiceField(choices=[("", "Todos"), *Licenca.Tipo.choices], required=False)
    responsavel = forms.ModelChoiceField(
        label="Responsável", queryset=Usuario.objects.order_by("email"), required=False
    )
    situacao = forms.ChoiceField(
        label="Situação", choices=[("", "Todas"), *Licenca.Situacao.choices], required=False
    )


class HistoricoForm(forms.ModelForm):
    class Meta:
        model = Historico
        fields = ["acao", "descricao", "protocolo", "proximo_prazo"]
        widgets = {"proximo_prazo": campo_data()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["acao"].choices = [
            ("", "Selecione uma ação"),
            *Historico.Acao.choices[2:],
        ]
