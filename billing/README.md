# Aurora Billing: Stripe Checkout e créditos

Serviço independente do motor geoespacial. O MVP vende pacotes digitais em BRL e credita saldo interno somente após webhook Stripe autenticado. Não implementa compra, custódia ou transferência de AURORA I.D./TON.

## Segurança e limites

- Serviço interno: AURORA_BILLING_SERVICE_TOKEN é obrigatório para checkout, consulta de saldo, consumo e reembolso. O backend principal deve autenticar a pessoa e chamar este serviço servidor-servidor. Nunca envie esse token ao navegador.
- STRIPE_SECRET_KEY e STRIPE_WEBHOOK_SECRET são segredos exclusivamente server-side.
- O navegador recebe apenas a URL hospedada de Checkout.
- Preço e créditos vêm do catálogo server-side; o cliente não escolhe preço nem quantidade.
- Webhook verifica assinatura, referência, sessão, moeda, total e metadados; ledger e evento são gravados em transação SQLite com restrições de unicidade.
- Requisições de checkout reutilizam request_id; eventos duplicados não duplicam créditos.
- SQLite serve apenas para desenvolvimento/instância única. Antes de escalar, migrar ledger para PostgreSQL, habilitar backups, monitoramento e controles de acesso.
- Este MVP ainda não integra autenticação de usuários, interface de compra, estornos de pagamento/chargebacks, fiscalidade, nem deployment. Não disponibilizar publicamente antes dessas etapas.

## Configuração

Copie .env.example para ambiente de servidor seguro. Crie no Stripe produtos/preços avulsos em BRL e configure AURORA_BILLING_PACKS_JSON com Price IDs e valores exatos em centavos. O arquivo de exemplo usa preços zero de propósito e bloqueia checkout até a configuração.

Exemplo ilustrativo, não é preço comercial aprovado:

~~~json
{"starter":{"price_id":"price_x","amount_brl_cents":1500,"credits":10},"pro":{"price_id":"price_y","amount_brl_cents":3900,"credits":30},"studio":{"price_id":"price_z","amount_brl_cents":9900,"credits":100}}
~~~

## Executar

~~~bash
python -m pip install -r billing/requirements.txt
export PYTHONPATH=billing
uvicorn aurora_billing.app:APP --host 127.0.0.1 --port 8081
~~~

Configure no Stripe o endpoint POST /v1/webhooks/stripe para checkout.session.completed e checkout.session.async_payment_succeeded.

## API interna

~~~http
POST /v1/checkout
Authorization: Bearer <AURORA_BILLING_SERVICE_TOKEN>
Content-Type: application/json

{"user_id":"id-interno-do-cliente","pack_id":"starter","request_id":"id-unico-da-operacao"}
~~~

Resposta contém checkout_url; o backend autenticado deve redirecionar o navegador para essa URL.

~~~http
GET /v1/balance/{user_id}
Authorization: Bearer <AURORA_BILLING_SERVICE_TOKEN>
~~~

## Consumo e reembolso interno

Antes de executar uma análise, somente o backend autenticado chama POST /v1/credits/consume com user_id, analysis_id, credits e request_id único. O débito é atômico, impede saldo negativo e é idempotente. Se a análise falhar e não for entregue, o backend pode chamar POST /v1/credits/refund com user_id, operation_id retornado no consumo e request_id único do reembolso. Cada consumo só pode ser reembolsado uma vez.

Estes endpoints ainda não estão ligados aos callbacks públicos do Gradio/CLI: o aplicativo precisa primeiro de autenticação de clientes e política server-side de custo por análise. Nunca exponha o token interno ao navegador.

## Testes

~~~bash
python -m pip install -r billing/requirements-dev.txt
PYTHONPATH=billing python -m pytest -q billing/tests
~~~

Testes simulados não comprovam cobrança real. Nunca colocar chaves reais no Git, issues, logs ou aplicativo móvel.
