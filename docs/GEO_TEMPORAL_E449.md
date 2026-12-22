# E449 — Handoff temporal documental

O relatório real contém case.necessidades, triagem, cobertura e fatos
revisados, mas não contém, em geral, identificador de produto científico,
extensão EPSG:3857 e instantes exatos. Não extraímos esses valores de
linguagem natural nem presumimos que a fonte ofereça dados.

O produtor editorial pode anexar a seleção **já revisada** ao relatório
revisao.json na chave opcional geo_temporal_e449 (objeto
need_id -> seleção); preserva o brief autorizado. Alternativamente
um brief registrado pode trazer a mesma seleção em cada
case.necessidades[i].geo_temporal_e449. Não informar ambos.

Cada seleção deve respeitar:

- schema: coringa.geo.temporal.handoff.e449.v1, publish:false.
- scope: resultado exato de
  src.v4.formatos.geo_temporal_intake_e448.obligation(need,case)
  (caso, necessidade, ação, fatos com ID/texto/fonte, propagação e tipo).
- request: solicitação E448 válida com ID, título, produto do cadastro
  benchmarks/e448/products.json, tipo correspondente, **BBOX do
  enquadramento** em EPSG:3857, lista cronológica explícita de instantes
  na cadência do produto e duração. Não inferir datas, inventar
  coordenadas ou inventar trajetórias. BBOX enquadra o dado e não é
  limite do fenômeno. background e context_labels opcionais
  (por padrão NASA Blue Marble e localidades de referência Natural
  Earth para novas seleções; NONE e false desativam respectivamente).
- review: origin:"CURADORIA_DOCUMENTAL_E405", publish:false,
  selection_sha256 de digest({"scope":scope,"request":request})
  (JSON canônico), basis justificativa documental da seleção.
  anchors contém exatamente product,area,time.
  Cada âncora inclui source, original_sha256, text_sha256,
  excerpt literal e value idêntico ao valor selecionado:
  product.value={"product":request.product,"kind":request.required_kind},
  area.value=request.bbox, time.value=request.times.
  Área e tempo exigem fact_id e trecho dentro da evidência
  documental daquele fato. Produto exige URL exata cadastrada e trecho
  da documentação do produto já adquirida. Todos os documentos devem
  estar em documentos-factuais/indice.json com origem REDE, estado
  OBTIDO e respectivos bytes originais e texto extraído íntegros.
  Todos os fatos da necessidade devem estar
  VERIFICADA_DOCUMENTALMENTE em verificacao-factual.json e
  vinculados a passagens verificadas do acervo. Não basta indicar uma
  URL ou marcar uma flag de aprovação.

O compilador abre somente a rota de **candidato privado** para
necessidades classificadas como território, DELEGAR_ATLAS e sem
bloqueio factual. A estrutura não prova por si que a ciência representada
sustente a narração: a revisão independente E448 dos bytes efetivos
continua indispensável antes do bridge de cobertura. Sem dados ou sem
revisão, não há admissão, nem fallback de dois pontos quando a
propagação exige campo temporal. Não se cria selo de aprovação humana.

E413 e a entrega canônica E405 reconciliam solicitações antes dos mapas.
Entradas E448 manuais não são sobrescritas; solicitações E449 próprias
são hashadas e reusadas sem regravar bytes idênticos. Seleção alterada,
retirada ou que perde sua evidência expulsa o respectivo comprovante
derivado do índice vigente. O cache E448 valida o pacote e sua revisão
contra o request e escopo exatos antes de reusar; acervo bruto imutável
continua disponível. Sem campo e sem requests prévios não se lê o
acervo, não se inicia rede/render. Em replay preservado ou E413 sem
--rede, a rota usa cache apenas.
