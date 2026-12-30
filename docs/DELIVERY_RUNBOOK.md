# Runbook de entrega — primeiro serviço pago

## Gate 0 — segurança antes de receber dados
- Não usar a instância pública de Gradio para dados de clientes. O repositório declara que o servidor não implementa login, controle de acesso, quotas por usuário ou antivírus.
- Até haver implantação segura, processar somente em ambiente privado e isolado, com acesso restrito ao operador.
- Não colocar arquivos de clientes, credenciais, tokens ou segredos em issues, commits, logs públicos, GitHub Actions ou artefatos públicos.
- Preferir dados públicos/licenciados e remover metadados pessoais ou coordenadas sensíveis quando não forem necessários.
- Definir por escrito canal de transferência, retenção, devolução e exclusão antes do recebimento.

## Gate 1 — contratação
1. Receber ficha de entrada.
2. Confirmar autoridade do solicitante e permissão de uso dos dados.
3. Verificar compatibilidade técnica e disponibilidade de fontes.
4. Enviar proposta com escopo, exclusões, preço, prazo, pagamento e limitações.
5. Formalizar contrato/aceite e documento de cobrança adequado.
6. Confirmar pagamento inicial antes de reservar capacidade e iniciar.

## Gate 2 — execução
1. Registrar ID do estudo, versão do repositório, commit, ambiente e operador.
2. Preservar o original em área privada somente leitura.
3. Calcular SHA-256 das entradas e registrar fonte/licença/data de aquisição.
4. Validar CRS, geotransform, resolução, nodata, bandas, datas e máscara.
5. Executar somente a trilha aprovada e compatível com as entradas.
6. Registrar parâmetros, versões, duração, pixels válidos, erros e limitações.
7. Não transformar agrupamentos não rotulados em classes temáticas.
8. Não declarar validação independente quando houver apenas concordância com MapBiomas.
9. Reexecutar checagens de integridade e confirmar que o original não foi alterado.

## Gate 3 — controle de qualidade
- Reabrir os GeoTIFFs de saída e conferir CRS, transform, dimensões, dtype e nodata.
- Validar JSON contra o schema aplicável e verificar hashes.
- Conferir consistência entre relatório, mapas e arquivos.
- Verificar se o texto não contém coordenadas/nomes de arquivos sensíveis desnecessários.
- Marcar referências indisponíveis como indisponíveis; nunca preencher métricas ausentes.
- Fazer revisão humana do relatório e das limitações.

## Gate 4 — entrega e encerramento
1. Enviar pacote por canal privado acordado.
2. Realizar apresentação remota dentro do escopo.
3. Registrar aceite ou correções factuais.
4. Receber saldo antes da liberação final, se essa condição estiver no contrato.
5. Emitir documento fiscal conforme orientação contábil.
6. Apagar arquivos temporários e cópias conforme política/contrato; registrar conclusão da limpeza.
7. Guardar apenas evidências contratuais e técnicas que a empresa esteja autorizada/obrigada a reter.
8. Solicitar autorização separada antes de publicar nome, logotipo, dados ou estudo de caso do cliente.

## Não conformidades e incidentes
- Interromper processamento se houver dados sem licença/autorização, risco de exposição, malware suspeito, metadados sensíveis ou divergência material.
- Preservar logs mínimos necessários, restringir acesso e notificar o responsável conforme contrato e plano de incidentes.
- Não prometer resultado científico ou decisão ambiental autônoma.
