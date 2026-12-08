# Sistema Integrado de Gestão e Monitoramento de Licenças e Documentos

MVP de Experiência Prática III da UNICID, desenvolvido para demonstrar o fluxo da Futura Consultoria. O sistema permite cadastrar clientes e documentos, acompanhar prazos no painel e registrar comunicações, orçamentos, solicitações, protocolos e andamentos.

## Rodar no computador

Requisitos: Python 3.12 e Git. Para começar, use o SQLite local. Execute na pasta do projeto, em um ambiente virtual Python.

```console
python -m pip install -r requirements.txt
```

Ative o modo de desenvolvimento na sessão do terminal.

```powershell
$env:DJANGO_DEBUG = "1"
```

Em Bash, use `export DJANGO_DEBUG=1`. Em seguida, execute:

```console
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Abra http://127.0.0.1:8000/ e entre com o e-mail e a senha cadastrados. Use o menu **Clientes** para cadastrar o primeiro cliente e **Novo documento** no painel para cadastrar uma licença, certificado ou documento. Crie usuários adicionais em **Administração**.

## Prazos

A classificação segue a data local de São Paulo. Os limites de renovação e vencimento são inclusivos. Se o prazo de renovação estiver vazio, a validade é usada como referência para o alerta.

| Situação | Regra, em ordem de prioridade |
| --- | --- |
| Vencida | Validade ultrapassada |
| Expirada | Prazo de renovação ultrapassado, com a validade ainda em dia |
| Alerta | Dentro da antecedência configurada, incluindo o próprio dia do prazo |
| Vigente | Antes da janela de alerta |

## PostgreSQL e testes

Para usar PostgreSQL 17, crie o banco e defina `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` e `POSTGRES_PORT` antes de migrar. A integração contínua executa as verificações, migrações e testes com PostgreSQL 17.

```console
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Os usuários autenticados compartilham a mesma carteira de clientes e licenças neste MVP. Use dados fictícios na demonstração. Antes de configurar um ambiente de uso real, defina `DJANGO_SECRET_KEY` e `DJANGO_ALLOWED_HOSTS` e mantenha o modo de desenvolvimento desativado.
