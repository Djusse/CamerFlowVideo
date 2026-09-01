import httpx
import io
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from PyPDF2 import PdfReader
except ImportError:
    PdfReader = None
    logger.warning("[ContentExtractor] PyPDF2 non installé — extraction PDF désactivée")

try:
    import docx as docx_lib
except ImportError:
    docx_lib = None
    logger.warning("[ContentExtractor] python-docx non installé — extraction DOCX désactivée")

try:
    import openpyxl
except ImportError:
    openpyxl = None
    logger.warning("[ContentExtractor] openpyxl non installé — extraction Excel désactivée")


class ContentExtractor:

    @staticmethod
    def _strip_html(html: str) -> str:
        """Supprime les balises HTML et normalise le texte."""
        # Supprimer les scripts et styles
        html = re.sub(r"<(script|style)[^>]*>.*?</(script|style)>", "", html, flags=re.DOTALL | re.IGNORECASE)
        # Remplacer les balises block par des sauts de ligne
        html = re.sub(r"<(br|p|div|h[1-6]|li|tr)[^>]*>", "\n", html, flags=re.IGNORECASE)
        # Supprimer toutes les balises restantes
        html = re.sub(r"<[^>]+>", " ", html)
        # Décoder les entités HTML courantes
        html = html.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">") \
                   .replace("&nbsp;", " ").replace("&quot;", '"').replace("&#39;", "'")
        # Nettoyer les espaces et lignes vides multiples
        html = re.sub(r"[ \t]+", " ", html)
        html = re.sub(r"\n{3,}", "\n\n", html)
        return html.strip()

    async def extract_from_url(self, url: str) -> str:
        """Extrait le contenu textuel d'une URL (max 8000 caractères)."""
        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                response = await client.get(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; CamerFlowVideo/1.0)"}
                )
                if response.status_code == 200:
                    content_type = response.headers.get("content-type", "")
                    if "html" in content_type:
                        return self._strip_html(response.text)[:8000]
                    else:
                        return response.text[:8000]
                logger.warning(f"[ContentExtractor] URL {url} a retourné HTTP {response.status_code}")
                return ""
        except Exception as e:
            logger.error(f"[ContentExtractor] Erreur d'extraction URL {url}: {e}")
            return ""

    def extract_from_pdf(self, content: bytes) -> str:
        """Extrait le texte d'un fichier PDF binaire."""
        if not PdfReader:
            return "PyPDF2 n'est pas installé"
        try:
            reader = PdfReader(io.BytesIO(content))
            pages_text = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    pages_text.append(text)
            result = "\n".join(pages_text)
            logger.info(f"[ContentExtractor] PDF extrait : {len(result)} caractères sur {len(reader.pages)} pages")
            return result
        except Exception as e:
            logger.error(f"[ContentExtractor] Erreur extraction PDF : {e}")
            return ""

    def extract_from_docx(self, content: bytes) -> str:
        """
        Extrait le texte d'un fichier DOCX binaire.
        Extrait paragraphes ET cellules de tableaux.
        """
        if not docx_lib:
            return "python-docx n'est pas installé"
        try:
            doc = docx_lib.Document(io.BytesIO(content))
            parts = []

            # 1. Paragraphes normaux (titres, corps de texte)
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    parts.append(text)

            # 2. Tableaux (souvent riches en données : slides, fiches produit, etc.)
            for table in doc.tables:
                for row in table.rows:
                    row_cells = []
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        if cell_text:
                            row_cells.append(cell_text)
                    if row_cells:
                        parts.append(" | ".join(row_cells))

            result = "\n".join(parts)
            logger.info(f"[ContentExtractor] DOCX extrait : {len(result)} caractères, {len(doc.paragraphs)} §, {len(doc.tables)} tableaux")
            return result
        except Exception as e:
            logger.error(f"[ContentExtractor] Erreur extraction DOCX : {e}")
            return ""

    def extract_from_excel(self, content: bytes) -> str:
        """Extrait tout le texte d'un fichier Excel binaire (toutes les feuilles)."""
        if not openpyxl:
            return "openpyxl n'est pas installé"
        try:
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            result_parts = []
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                sheet_text = [f"--- SHEET: {sheet_name} ---"]
                for row in ws.iter_rows(values_only=True):
                    row_vals = [str(c).strip() for c in row if c is not None]
                    if row_vals:
                        sheet_text.append(" | ".join(row_vals))
                if len(sheet_text) > 1:
                    result_parts.append("\n".join(sheet_text))
            wb.close()
            return "\n\n".join(result_parts)
        except Exception as e:
            logger.error(f"[ContentExtractor] Erreur extraction Excel : {e}")
            return ""


content_extractor = ContentExtractor()
