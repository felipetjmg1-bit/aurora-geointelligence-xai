"""AURORA GEOINTELLIGENCE COMMAND CENTER — CPU-first Gradio demo."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_UPLOAD_MB = max(1, int(os.getenv("AURORA_MAX_UPLOAD_MB", "100")))
sys.path.insert(0, str(ROOT / "src"))

import gradio as gr
import matplotlib.pyplot as plt
import rasterio
from aurora_geointelligence.deployment_security import resolve_deployment_auth
from aurora_geointelligence.services import (
    analyze_upload, inspect_environment as inspect_environment_service,
    compare_environment as compare_environment_service,
    monitor_sentinel2, discover_sentinel2 as discover_sentinel2_service,
    assemble_sentinel2_assets as assemble_sentinel2_assets_service,
    validate_mapbiomas as validate_mapbiomas_service,
)


def analyze(upload, n_clusters, index_type, band_a, band_b):
    if not upload:
        raise gr.Error("Envie uma imagem PNG, JPEG, TIFF ou GeoTIFF.")
    try:
        original, overlay, index_img, archive, report_json = analyze_upload(
            upload, n_clusters, index_type, band_a, band_b
        )
        return (
            gr.update(value=original, visible=True),
            gr.update(value=overlay, visible=True),
            gr.update(value=index_img, visible=index_img is not None),
            gr.update(value=archive, visible=True),
            gr.update(value=report_json, visible=True),
        )
    except Exception as exc:
        raise gr.Error(f"Falha na análise: {exc}") from exc


def inspect_environment(upload):
    if not upload:
        raise gr.Error("Envie um GeoTIFF para inspeção.")
    try:
        return gr.update(value=inspect_environment_service(upload), visible=True)
    except Exception as exc:
        raise gr.Error(f"Falha na inspeção: {exc}") from exc


def compare_environment(before, after, threshold):
    if not before or not after:
        raise gr.Error("Envie as duas cenas GeoTIFF.")
    try:
        report_json, delta_path, mask_path = compare_environment_service(before, after, threshold)
        return (
            gr.update(value=report_json, visible=True),
            gr.update(value=delta_path, visible=True),
            gr.update(value=mask_path, visible=True),
        )
    except Exception as exc:
        raise gr.Error(f"Falha na comparação: {exc}") from exc


def create_delta_preview(raster_path):
    fd, preview_path = tempfile.mkstemp(prefix="aurora_delta_preview_", suffix=".png")
    os.close(fd)
    try:
        with rasterio.open(raster_path) as dataset:
            height = min(dataset.height, 1200)
            width = min(dataset.width, 1200)
            data = dataset.read(
                1, out_shape=(height, width), masked=True,
                resampling=rasterio.enums.Resampling.nearest,
            )
            bounds = dataset.bounds
            crs_label = dataset.crs.to_string() if dataset.crs else "CRS não informado"
        fig, ax = plt.subplots(figsize=(10, 7), constrained_layout=True)
        image = ax.imshow(
            data, extent=(bounds.left, bounds.right, bounds.bottom, bounds.top),
            origin="upper", cmap="RdYlGn",
        )
        ax.set_title("Aurora GeoIntelligence | Diferença temporal de NDVI")
        ax.set_xlabel("Coordenada X")
        ax.set_ylabel("Coordenada Y")
        fig.colorbar(image, ax=ax, label="NDVI posterior - anterior")
        fig.text(0.01, 0.01, crs_label, fontsize=8)
        fig.savefig(preview_path, dpi=130)
        plt.close(fig)
        return preview_path
    except Exception:
        Path(preview_path).unlink(missing_ok=True)
        raise


def run_amazon_monitoring(before, after, red_band, nir_band, scl_band, threshold):
    if not before or not after:
        raise gr.Error("Envie as duas cenas Sentinel-2 L2A preparadas.")
    try:
        report_json, *outputs = monitor_sentinel2(
            before, after, red_band, nir_band, scl_band, threshold
        )
        preview = create_delta_preview(outputs[2])
        values = [report_json, *outputs, preview]
        return tuple(gr.update(value=v, visible=True) for v in values)
    except Exception as exc:
        raise gr.Error(f"Falha no fluxo de monitoramento: {exc}") from exc


def discover_sentinel2(west, south, east, north, start_date, end_date, max_cloud, limit):
    try:
        result = discover_sentinel2_service(
            west, south, east, north, start_date, end_date, max_cloud, limit
        )
        return gr.update(value=json.dumps(result, ensure_ascii=False, indent=2), visible=True)
    except Exception as exc:
        raise gr.Error(f"Falha na descoberta Sentinel-2: {exc}") from exc


def assemble_sentinel2_assets(red_href, nir_href, scl_href):
    try:
        report_json, stack_path = assemble_sentinel2_assets_service(red_href, nir_href, scl_href)
        return (
            gr.update(value=report_json, visible=True),
            gr.update(value=stack_path, visible=True),
        )
    except Exception as exc:
        raise gr.Error(f"Falha ao montar stack Sentinel-2: {exc}") from exc


def validate_mapbiomas(predicted, reference_before, reference_after, forest_codes):
    if not all((predicted, reference_before, reference_after)):
        raise gr.Error("Envie a máscara prevista e os dois mapas anuais de referência.")
    try:
        return gr.update(
            value=validate_mapbiomas_service(
                predicted, reference_before, reference_after, forest_codes
            ),
            visible=True,
        )
    except Exception as exc:
        raise gr.Error(f"Falha na comparação com a referência cartográfica: {exc}") from exc


AURORA_CSS = """
:root {
  --font: "Candara", "Trebuchet MS", sans-serif;
  --font-mono: "Consolas", monospace;
  --body-background-fill: #07111f;
  --background-fill-primary: #07111f;
  --background-fill-secondary: #07111f;
  --background-fill-secondary-hover: #0c1d2b;
  --body-text-color: #e9f3fb;
  --body-text-color-subdued: #a4bdc8;
  --border-color-primary: #244151;
  --block-background-fill: transparent;
  --block-border-color: #244151;
  --block-title-text-color: #f5fbff;
  --block-label-text-color: #9db4c0;
  --block-label-background-fill: #07111f;
  --block-label-border-color: transparent;
  --block-info-text-color: #8fa9b8;
  --block-shadow: none;
  --input-background-fill: transparent;
  --input-background-fill-focus: transparent;
  --input-border-color: #244151;
  --input-border-color-focus: #2ad4a8;
  --input-placeholder-color: #5f7d8d;
  --input-shadow: none;
  --input-shadow-focus: none;
  --code-background-fill: #07111f;
  --code-border-color: #244151;
  --button-primary-background-fill: #2ad4a8;
  --button-primary-background-fill-hover: #4ce3c0;
  --button-primary-text-color: #05231c;
  --button-primary-text-color-hover: #05231c;
  --button-primary-border-color: transparent;
  --button-primary-border-color-hover: transparent;
  --button-primary-shadow: none;
  --button-primary-shadow-hover: none;
  --button-secondary-background-fill: transparent;
  --button-secondary-background-fill-hover: #0c1d2b;
  --button-secondary-text-color: #cfe3ec;
  --button-secondary-border-color: #244151;
  --button-secondary-border-color-hover: #2ad4a8;
  --button-secondary-shadow: none;
  --button-cancel-background-fill: #3a1520;
  --button-cancel-background-fill-hover: #54202e;
  --button-cancel-text-color: #f0b8c4;
  --button-cancel-border-color: #6b2a3a;
  --checkbox-background-color: #0a1626;
  --checkbox-background-color-hover: #0d1e30;
  --checkbox-background-color-focus: #0d1e30;
  --checkbox-background-color-selected: #2ad4a8;
  --checkbox-border-color: #2a4a5c;
  --checkbox-border-color-focus: #2f8f8f;
  --checkbox-border-color-selected: #2ad4a8;
  --checkbox-label-background-fill: transparent;
  --checkbox-label-background-fill-selected: #12293b;
  --checkbox-label-border-color: transparent;
  --checkbox-label-border-color-selected: #2a7f8f;
  --checkbox-label-text-color: #cfe3ec;
  --checkbox-label-text-color-selected: #f5fbff;
  --slider-color: #2ad4a8;
  --table-odd-background-fill: #0c1a29;
  --table-even-background-fill: #0a1626;
  --table-border-color: #1b3a4a;
  --table-text-color: #d7e8f2;
  --accordion-text-color: #cfe3ec;
  --stat-background-fill: #0c1a29;
}
* {scrollbar-width: none}
::-webkit-scrollbar {width: 0; height: 0; display: none}
body {
  background: #07111f;
  color: #e9f3fb;
  font-family: "Candara", "Trebuchet MS", sans-serif;
}
a {color: #70ddc1}


.gradio-container {
  width: 100%;
  max-width: 1440px !important;
  margin: auto;
  padding: clamp(16px, 2.5vw, 40px) clamp(16px, 4vw, 72px) !important;
  background: #07111f !important;
}
.gradio-container .main.app {padding-inline: 0 !important}
.gradio-container > *, .block, .row > *, .column > *, .wrap, .prose {min-width: 0}
.prose, .wrap {overflow-wrap: break-word}
.row {align-items: flex-start}
.row > .column, .row > .block, .row > .form {min-height: 0}


#aurora-header {padding: 10px 0 20px; border-bottom: 1px solid var(--border-color-primary)}
#aurora-header .eyebrow {
  color: #70ddc1; font: 600 .68rem "Bahnschrift", "Trebuchet MS", sans-serif;
  letter-spacing: .2em; text-transform: uppercase; margin: 0 0 8px;
}
#aurora-header h1 {
  color: #f5fbff; margin: 0 0 4px;
  font: 400 clamp(1.7rem, 3vw, 2.6rem)/1.13 "Bahnschrift", "Trebuchet MS", sans-serif;
  letter-spacing: -.035em;
}
#aurora-header p {color: #a4bdc8; margin: 0; font-size: .88rem}
.aurora-footer {
  border-top: 1px solid var(--border-color-primary);
  padding-top: 18px; margin-top: 28px;
  color: #a4bdc8; font-size: .8rem; line-height: 1.5;
}
.aurora-footer strong {color: #cbdde5; font-weight: 500}


.tabitem > .column > .block.hide-container .prose p {font-size: .85rem; color: #7d9aa8}


.tabs .tab-container {
  overflow-x: auto; scrollbar-width: none; scroll-snap-type: x proximity;
  border-bottom: 1px solid var(--border-color-primary);
  background: transparent;
}
.tabs .tab-container::-webkit-scrollbar {display: none}
.tabs button[role="tab"] {
  font: 600 .88rem "Bahnschrift", "Trebuchet MS", sans-serif;
  padding: 14px 18px; white-space: nowrap; scroll-snap-align: start;
  color: var(--body-text-color-subdued);
  border-radius: 0; background: transparent;
}
.tabs button[role="tab"]:hover {color: #e9f3fb}
.tabs button[role="tab"][aria-selected="true"] {
  color: #f5fbff;
  box-shadow: inset 0 -2px 0 #2ad4a8;
}
.tabs button[role="tab"]:focus-visible,
.gradio-container button:focus-visible,
.gradio-container input:focus-visible,
.gradio-container textarea:focus-visible {
  outline: 2px solid #2ad4a8 !important; outline-offset: 2px;
}


.gr-group {background: transparent !important}
.gr-group .gr-group {
  border: 1px solid var(--border-color-primary);
  border-radius: 10px;
  background: transparent;
  padding: clamp(14px, 2vw, 22px);
}
.gr-group .styler {
  background: transparent !important;
  --block-radius: 8px;
  --block-border-width: 0px;
  --layout-gap: 12px;
  --form-gap-width: 10px;
  --button-border-width: 1px;
  --button-large-radius: 8px;
  --button-small-radius: 8px;
}
.aurora-quality-panels .gr-group .styler {
  gap: 12px;
  flex: 1;
}
.aurora-quality-panels > .column {gap: 0}
.aurora-quality-panels .aurora-upload-grid {gap: 12px !important}
.aurora-quality-panels .aurora-panel-action {margin-top: auto}
.aurora-quality-panels .aurora-report {margin-top: 16px}
@media (min-width: 1101px) {
  .aurora-quality-panels {align-items: stretch}
  .aurora-quality-panels > .column {display: flex; flex-direction: column}
  .aurora-quality-panels > .column > .gr-group,
  .aurora-quality-panels > .column > .gr-group > .gr-group {flex: 1}
}

.gr-group .gr-accordion {
  border: none !important;
  border-bottom: 1px solid var(--border-color-primary) !important;
  border-radius: 0 !important;
}

.gr-group .prose p {color: #a4bdc8; font-size: .85rem; margin: 0}
.gr-group .prose p:has(strong) {margin-bottom: 2px}
.gr-group .prose strong {
  color: #b8ccd8; font-size: .72rem; font-weight: 600;
  text-transform: uppercase; letter-spacing: .09em;
}


button.lg {min-height: 44px !important; font-size: .94rem; font-weight: 600}
.gradio-container button.primary {
  border-radius: 8px; transition: background-color .18s ease, transform .18s ease;
}
.gradio-container button.primary:hover {transform: translateY(-1px)}
.gradio-container button.primary:active {transform: none}


.upload-container {
  border: 1px dashed #36586a;
  border-radius: 10px;
  background: transparent;
  transition: border-color .15s ease;
  height: auto !important;
  min-height: clamp(130px, 15vh, 170px) !important;
}
.upload-container > .wrap {height: auto !important; min-height: 0 !important}

.upload-container .icon-wrap {width: 20px; height: 20px}
.upload-container .wrap {font-size: .85rem; color: #a4bdc8; line-height: 1.5}
.upload-container .wrap .or {opacity: .45}
.upload-container:hover {border-color: #2ad4a8}
.file-preview tr.file {background: transparent !important}

.block.auto-margin {border: none !important}

.gr-accordion {background: transparent !important}
.gradio-container .form {background: transparent !important; border-color: transparent !important}
.block.hide-container {background: transparent !important}

.input-container, .tab-like-container, .secondary-wrap, .wrap-inner {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
}
input[type="text"], input[type="number"], textarea,
input[data-testid="number-input"] {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}

.tab-like-container {border: none !important}
.tab-like-container input {color: #e9f3fb}
.reset-button {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  color: #6f8b9a;
  transition: color .15s ease;
}
.reset-button:hover {color: #2ad4a8}

.container, .wrap, .wrap-inner, .secondary-wrap, .head {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
}
.gradio-container input, .gradio-container textarea, .gradio-container select {
  color: #e9f3fb;
  caret-color: #2ad4a8;
}
.gradio-container input::placeholder, .gradio-container textarea::placeholder {
  color: #809aa8;
}
.gradio-container .gr-accordion > button {
  background: transparent; color: #cbdde5;
  min-height: 44px;
}
.gradio-container .gr-accordion > button .icon {
  transition: transform .18s ease; transform: rotate(0deg) !important;
}
.gradio-container .gr-accordion > button.open .icon {transform: rotate(180deg) !important}
.gradio-container [data-testid="number-input"] {min-height: 44px}
.gradio-container .reset-button {min-width: 44px; min-height: 44px}

input[type="number"]::-webkit-outer-spin-button,
input[type="number"]::-webkit-inner-spin-button {-webkit-appearance: none; margin: 0}
input[type="number"] {-moz-appearance: textfield; appearance: textfield}


.aurora-img img {
  max-height: 44vh; max-width: 100%; height: auto;
  object-fit: contain; display: block; margin: 0 auto;
}


.aurora-report {
  max-height: 52vh; overflow-y: auto; border-radius: 8px;
}

footer {display:none !important}

@media (max-width: 1100px) {
  .aurora-quality-panels {flex-direction: column !important}
  .aurora-quality-panels > * {width: 100% !important}
}
@media (max-width: 900px) {
  .aurora-upload-grid, .aurora-result-grid {flex-direction: column !important}
  .aurora-upload-grid > *, .aurora-result-grid > * {width: 100% !important}
  .tabitem .secondary-wrap > input[role="combobox"] {
    padding-block: 14px !important;
  }
  .tabs .tab-container {
    display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0 8px; overflow: visible;
  }
  .tabs button[role="tab"] {
    width: 100%; min-height: 54px; padding: 10px;
    text-align: left; white-space: normal; line-height: 1.25;
    overflow-wrap: normal; word-break: normal;
  }
  .upload-container {min-height: 76px !important; border-style: solid}
  .upload-container [data-testid="upload-text"] {
    font-size: 0; line-height: 1; justify-content: center;
  }
  .upload-container [data-testid="upload-text"] .icon-wrap,
  .upload-container [data-testid="upload-text"] .or {display: none}
  .upload-container [data-testid="upload-text"]::after {
    content: "Toque para selecionar arquivo";
    font-size: .9rem; line-height: 1.4; color: #b8d5df;
  }
  button {min-height: 44px}
}
@media (max-width: 640px) {
  .gradio-container {padding: 18px 16px calc(40px + env(safe-area-inset-bottom)) !important}
  #aurora-header {padding-bottom: 16px}
  #aurora-header .eyebrow {font-size: .64rem; letter-spacing: .12em}
  .tabs .tab-container {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .tabs button[role="tab"] {
    min-height: 58px; padding: 9px 10px; font-size: .86rem;
  }
  .aurora-field-pair {flex-direction: row !important; flex-wrap: wrap}
  .aurora-field-pair > * {min-width: min(100%, 135px) !important; flex: 1 1 135px}
  input[type="text"], input[type="number"],
  input[role="combobox"], textarea {font-size: 16px !important}
  .gr-group .gr-group {padding: 14px}
  .block button {width: 100%}
  .aurora-img img {max-height: 38vh}
  .aurora-report {max-height: min(54vh, 420px)}
}
@media (prefers-reduced-motion: reduce) {
  .gradio-container button.primary, .upload-container {transition: none}
  .gradio-container button.primary:hover {transform: none}
}
"""

with gr.Blocks(title="AURORA GEOINTELLIGENCE COMMAND CENTER", analytics_enabled=False) as demo:
    gr.Markdown("""
    <div id="aurora-header">
      <div class="eyebrow">Impulso Digital / GeoInteligência</div>
      <h1>Aurora GeoIntelligence</h1>
      <p>Análise geoespacial com evidências rastreáveis</p>
    </div>
    """)
    with gr.Accordion("Transparência científica e governança", open=False):
        gr.Markdown("""
        **Segmentação** — agrupa cores com MiniBatchKMeans, sem atribuir classes semânticas nem declarar acurácia (não há rótulos de referência). Índices espectrais só são calculados quando as bandas são selecionadas pelo pesquisador.

        **Privacidade** — envie somente dados autorizados. Sem autenticação multiusuário nem garantia de conformidade LGPD.
        """)

    with gr.Tabs(overflow_behavior="wrap"):
        with gr.Tab("1 · Analisar imagem"):
            upload = gr.File(label="Imagem de entrada", file_types=[".png", ".jpg", ".jpeg", ".tif", ".tiff"], type="filepath")
            with gr.Group():
                with gr.Row(equal_height=False, elem_classes="aurora-field-pair"):
                    clusters = gr.Slider(2, 8, value=5, step=1, label="Grupos visuais")
                    index_type = gr.Dropdown(choices=["Nenhum", "NDVI", "MNDWI"], value="Nenhum", label="Índice espectral opcional")
                with gr.Accordion("Bandas do índice (opcional)", open=False):
                    with gr.Row(equal_height=False, elem_classes="aurora-field-pair"):
                        band_a = gr.Number(value=1, precision=0, label="Banda A (1-based)")
                        band_b = gr.Number(value=2, precision=0, label="Banda B (1-based)")
                    gr.Markdown("NDVI: A=NIR, B=vermelho. MNDWI: A=verde, B=SWIR. Para RGB simples, mantenha “Nenhum”.")
            run = gr.Button("Executar análise", variant="primary")
            with gr.Row(equal_height=False, elem_classes="aurora-result-grid"):
                original = gr.Image(label="Imagem original", elem_classes="aurora-img", type="pil", visible=False)
                overlay = gr.Image(label="Grupos visuais", elem_classes="aurora-img", type="pil", visible=False)
                index_view = gr.Image(label="Índice espectral", elem_classes="aurora-img", type="pil", visible=False)
            download = gr.File(label="Baixar pacote de resultados (JSON + PNG)", visible=False)
            report = gr.Code(label="Relatório rastreável (JSON)", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
            run.click(analyze, inputs=[upload, clusters, index_type, band_a, band_b], outputs=[original, overlay, index_view, download, report])

        with gr.Tab("2 · Inspecionar e comparar"):
            gr.Markdown("Inspeção e comparação de GeoTIFFs alinhados — diferença de bandas não equivale a classificação de desmatamento.")
            with gr.Row(equal_height=False, elem_classes="aurora-quality-panels"):
                with gr.Column():
                    with gr.Group():
                        gr.Markdown("**Inspeção de raster**")
                        quality_input = gr.File(label="GeoTIFF para inspeção de qualidade", file_types=[".tif", ".tiff"], type="filepath")
                        gr.Markdown("Relatório com CRS, resolução, dimensões, estatísticas e proveniência — sem parâmetros extras.")
                        quality_button = gr.Button("Inspecionar raster", variant="primary", elem_classes="aurora-panel-action")
                    quality_report = gr.Code(label="Relatório de qualidade e proveniência", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
                    quality_button.click(inspect_environment, inputs=quality_input, outputs=quality_report)
                with gr.Column():
                    with gr.Group():
                        gr.Markdown("**Comparação de cenas**")
                        with gr.Row(equal_height=False, elem_classes="aurora-upload-grid"):
                            before_input = gr.File(label="Cena anterior (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
                            after_input = gr.File(label="Cena posterior (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
                        with gr.Accordion("Ajuste fino", open=False):
                            change_threshold = gr.Number(value=0.1, minimum=0.000001, label="Limiar absoluto da diferença da banda 1")
                        change_button = gr.Button("Comparar cenas", variant="primary", elem_classes="aurora-panel-action")
                    change_report = gr.Code(label="Relatório de mudança e limitações", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
                    with gr.Row(equal_height=False):
                        delta_download = gr.File(label="Raster de diferença", visible=False)
                        mask_download = gr.File(label="Máscara binária de alteração", visible=False)
                    change_button.click(
                        compare_environment,
                        inputs=[before_input, after_input, change_threshold],
                        outputs=[change_report, delta_download, mask_download],
                    )

        with gr.Tab("3 · Monitorar NDVI"):
            gr.Markdown("Duas cenas Sentinel-2 L2A na mesma grade — a saída indica queda de NDVI, não confirma desmatamento.")
            with gr.Row(equal_height=False, elem_classes="aurora-upload-grid"):
                s2_before = gr.File(label="Cena anterior empilhada (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
                s2_after = gr.File(label="Cena posterior empilhada (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            with gr.Group():
                with gr.Accordion("Parâmetros das bandas", open=False):
                    with gr.Row(equal_height=False, elem_classes="aurora-field-pair"):
                        s2_red_band = gr.Number(value=1, precision=0, minimum=1, label="Banda vermelha (1-based)")
                        s2_nir_band = gr.Number(value=2, precision=0, minimum=1, label="Banda NIR (1-based)")
                        s2_scl_band = gr.Number(value=3, precision=0, minimum=0, label="Banda SCL (0 = não incluída)")
                s2_threshold = gr.Slider(0.05, 0.8, value=0.2, step=0.01, label="Limiar de queda do NDVI")
            s2_run = gr.Button("Executar monitoramento NDVI", variant="primary")
            s2_report = gr.Code(label="Relatório científico e proveniência", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
            with gr.Row():
                with gr.Column():
                    s2_ndvi_before = gr.File(label="NDVI anterior", visible=False)
                with gr.Column():
                    s2_ndvi_after = gr.File(label="NDVI posterior", visible=False)
                with gr.Column():
                    s2_delta = gr.File(label="Diferença NDVI", visible=False)
                with gr.Column():
                    s2_mask = gr.File(label="Máscara de queda NDVI", visible=False)
            s2_map = gr.Image(label="Pré-visualização cartográfica da diferença NDVI", elem_classes="aurora-img", type="filepath", visible=False)
            s2_run.click(
                run_amazon_monitoring,
                inputs=[s2_before, s2_after, s2_red_band, s2_nir_band, s2_scl_band, s2_threshold],
                outputs=[s2_report, s2_ndvi_before, s2_ndvi_after, s2_delta, s2_mask, s2_map],
            )

            with gr.Accordion("Painel opcional — obter cenas e montar stack (catálogo STAC + COGs)", open=False):
                gr.Markdown("**Passo 1 — Encontrar cenas (catálogo STAC)**")
                with gr.Row():
                    with gr.Column():
                        with gr.Row(elem_classes="aurora-field-pair"):
                            stac_west = gr.Number(value=-44.35, label="Oeste")
                            stac_south = gr.Number(value=-15.56, label="Sul")
                        with gr.Row(elem_classes="aurora-field-pair"):
                            stac_east = gr.Number(value=-44.29, label="Leste")
                            stac_north = gr.Number(value=-15.50, label="Norte")
                        with gr.Row(elem_classes="aurora-field-pair"):
                            stac_start = gr.Textbox(value="2025-06-01", label="Data inicial (AAAA-MM-DD)")
                            stac_end = gr.Textbox(value="2025-09-30", label="Data final (AAAA-MM-DD)")
                        with gr.Row(elem_classes="aurora-field-pair"):
                            stac_cloud = gr.Slider(0, 100, value=30, step=1, label="Cobertura máxima de nuvens (%)")
                            stac_limit = gr.Slider(1, 50, value=10, step=1, label="Máximo de cenas")
                        stac_button = gr.Button("Buscar cenas Sentinel-2", variant="primary")
                    with gr.Column():
                        stac_report = gr.Code(label="Cenas encontradas e links dos assets", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
                stac_button.click(
                    discover_sentinel2,
                    inputs=[stac_west, stac_south, stac_east, stac_north, stac_start, stac_end, stac_cloud, stac_limit],
                    outputs=stac_report,
                )

                gr.Markdown("**Passo 2 — Montar stack multibanda**")
                gr.Markdown("Copie os links HTTPS dos assets B04 (red), B08 (NIR) e SCL de uma cena encontrada acima. O Aurora lê os COGs por janelas, usa a grade B04 como referência, reamostra B08 por bilinear e SCL por vizinho mais próximo.")
                asset_red = gr.Textbox(label="URL asset B04 / red")
                asset_nir = gr.Textbox(label="URL asset B08 / NIR")
                asset_scl = gr.Textbox(label="URL asset SCL")
                assemble_button = gr.Button("Montar stack Sentinel-2", variant="primary")
                assemble_report = gr.Code(label="Relatório de aquisição e alinhamento", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
                assembled_stack = gr.File(label="Stack multibanda pronto para análise", visible=False)
                assemble_button.click(
                    assemble_sentinel2_assets,
                    inputs=[asset_red, asset_nir, asset_scl],
                    outputs=[assemble_report, assembled_stack],
                )

        with gr.Tab("4 · Validar MapBiomas"):
            gr.Markdown("Máscara binária × dois mapas anuais MapBiomas — mede concordância com a referência, não validação de campo.")
            with gr.Row(equal_height=False, elem_classes="aurora-upload-grid"):
                predicted_mask = gr.File(label="1 · Máscara prevista pelo Aurora (0, 1, 255)", file_types=[".tif", ".tiff"], type="filepath")
                mapbiomas_before = gr.File(label="2 · MapBiomas: ano inicial (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
                mapbiomas_after = gr.File(label="3 · MapBiomas: ano final (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            with gr.Group():
                forest_codes = gr.Textbox(
                    value="", placeholder="Ex.: 3",
                    label="Códigos das classes florestais, separados por vírgula",
                    info="Confira os códigos na legenda da coleção MapBiomas antes de executar (ex.: 3 = Floresta).",
                )
            validate_button = gr.Button("Calcular métricas de concordância", variant="primary")
            validation_report = gr.Code(label="Matriz de confusão e métricas de concordância", language="json", lines=16, wrap_lines=True, elem_classes="aurora-report", visible=False)
            validate_button.click(
                validate_mapbiomas,
                inputs=[predicted_mask, mapbiomas_before, mapbiomas_after, forest_codes],
                outputs=validation_report,
            )
            with gr.Accordion("Fontes oficiais", open=False):
                gr.Markdown(
                    "[MapBiomas downloads](https://brasil.mapbiomas.org/downloads/) · "
                    "[MapBiomas Cobertura 30m / Coleção 11](https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/) · "
                    "[Earth Search STAC](https://earth-search.aws.element84.com/v1)"
                )


    gr.Markdown(
        "**Impulso Digital Soluções em I.A. Ltda.** · Pesquisa geoespacial desenvolvida no Brasil. "
        "Não é ferramenta de decisão ambiental validada.",
        elem_classes="aurora-footer",
    )


if __name__ == "__main__":
    CLAMP_JS = """
    document.addEventListener('change', (e) => {
      const el = e.target;
      if (!(el instanceof HTMLInputElement) || el.type !== 'number') return;
      const v = parseFloat(el.value);
      if (isNaN(v)) return;
      const min = parseFloat(el.min), max = parseFloat(el.max);
      const c = Math.min(isNaN(max) ? v : max, Math.max(isNaN(min) ? v : min, v));
      if (c !== v) {
        el.value = String(c);
        el.dispatchEvent(new Event('input', {bubbles: true}));
      }
    }, true);
    """
    server_name, auth = resolve_deployment_auth(os.environ)
    demo.queue(default_concurrency_limit=2, api_open=False, max_size=8).launch(
        server_name=server_name,
        auth=auth,
        share=False,
        max_threads=4,
        server_port=int(os.getenv("PORT", "7860")),
        max_file_size=f"{MAX_UPLOAD_MB}mb",
        theme=gr.themes.Soft(primary_hue="emerald", secondary_hue="cyan"),
        css=AURORA_CSS,
        head=f"<script>{CLAMP_JS}</script>",
    )
