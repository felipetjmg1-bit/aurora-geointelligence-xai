# Changelog

Alterações relevantes serão registradas aqui. Versões e datas somente serão incluídas após releases reais.

## [Unreleased]
- Documentação de engenharia, critérios de validação e governança.

## [Unreleased]

- Corrigida a faixa de NumPy para compatibilidade com Python 3.10 e 3.11.
- Validados com sucesso CI CPU, testes, build do pacote, auditoria de dependências e captura real da interface Gradio no commit `1c272a2`.
- O deploy para Hugging Face foi corretamente ignorado sem `HF_TOKEN`; publicação remota continua condicionada à configuração do segredo.
