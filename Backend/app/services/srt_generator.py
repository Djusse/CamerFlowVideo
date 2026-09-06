"""
SRTGenerator — CamerFlow Pipeline V2
=====================================

Génère des fichiers de sous-titres .srt synchronisés à partir des timings
produits par TTSService (Edge TTS).

Règles de formatage :
- ≤ 2 lignes par bloc de sous-titre
- ≤ 42 caractères par ligne
- Timestamps au format HH:MM:SS,mmm
- Stockage dans MinIO à la clé pipeline/batches/{batch_id}/{row_id}/subtitles.srt

Requirements : 6.1, 6.2, 6.3, 6.4, 6.5
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared dataclass — réutilisé par tts_service.py via import depuis ce module
# ---------------------------------------------------------------------------

@dataclass
class WordTiming:
    """Représente le timing d'un mot individuel produit par Edge TTS."""
    word: str
    offset_ms: int
    duration_ms: int


# ---------------------------------------------------------------------------
# Internal block dataclass
# ---------------------------------------------------------------------------

@dataclass
class SRTBlock:
    """Un bloc de sous-titre SRT (entrée numérotée)."""
    sequence: int
    start_ms: int
    end_ms: int
    lines: List[str] = field(default_factory=list)

    def to_srt_entry(self, format_ts) -> str:
        """
        Formate le bloc en texte SRT :
            <séquence>
            <start> --> <end>
            <lignes>

            (ligne vide de séparation incluse)
        """
        start_ts = format_ts(self.start_ms)
        end_ts = format_ts(self.end_ms)
        text = "\n".join(self.lines)
        return f"{self.sequence}\n{start_ts} --> {end_ts}\n{text}\n\n"


# ---------------------------------------------------------------------------
# SRTGenerator
# ---------------------------------------------------------------------------

class SRTGenerator:
    """
    Génère des fichiers .srt synchronisés à partir de listes de WordTiming.

    Usage :
        generator = SRTGenerator()
        url = await generator.generate(timings, batch_id, row_id, storage_service)
    """

    MAX_CHARS_PER_LINE: int = 42
    MAX_LINES_PER_BLOCK: int = 2
    
    # CORRECTION : Paramètres pour améliorer la lisibilité des sous-titres
    MIN_SUBTITLE_DURATION_MS: int = 1500  # Durée minimale : 1.5 secondes
    SUBTITLE_OVERLAP_MS: int = 100  # Chevauchement entre sous-titres : 100ms

    # Clé MinIO : pipeline/batches/{batch_id}/{row_id}/subtitles.srt
    _MINIO_KEY_TEMPLATE = "pipeline/batches/{batch_id}/{row_id}/subtitles.srt"

    # ---------------------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------------------

    async def generate(
        self,
        timings: List[WordTiming],
        batch_id: str,
        row_id: str,
        storage_service: "StorageService",
    ) -> str:
        """
        Groupe les mots en blocs de ≤ 2 lignes × ≤ 42 chars, génère le fichier
        .srt et le stocke dans MinIO.

        Returns:
            URL MinIO du fichier .srt généré.
        """
        srt_content = self._build_srt_content(timings)
        object_key = self._MINIO_KEY_TEMPLATE.format(
            batch_id=batch_id, row_id=row_id
        )

        srt_bytes = srt_content.encode("utf-8")
        success = storage_service.put_object(
            object_name=object_key,
            data=srt_bytes,
            content_type="text/plain; charset=utf-8",
        )

        if not success:
            logger.error(
                "SRTGenerator: échec du stockage du fichier SRT — "
                "batch_id=%s row_id=%s key=%s",
                batch_id, row_id, object_key,
            )

        url = storage_service.get_object_url(object_key)
        logger.info(
            "SRTGenerator: fichier SRT généré — batch_id=%s row_id=%s "
            "blocs=%d url=%s",
            batch_id, row_id,
            len(self._group_words(timings)) if timings else 0,
            url,
        )
        return url or ""

    # ---------------------------------------------------------------------------
    # SRT content building
    # ---------------------------------------------------------------------------

    def _build_srt_content(self, timings: List[WordTiming]) -> str:
        """Construit la chaîne SRT complète à partir des timings."""
        if not timings:
            return ""

        blocks = self._group_words(timings)
        
        # CORRECTION : Ajuster les timings pour respecter durée minimale et overlap
        blocks = self._adjust_block_timings(blocks)
        
        parts: List[str] = []
        for block in blocks:
            parts.append(block.to_srt_entry(self._format_timestamp))
        return "".join(parts)

    # ---------------------------------------------------------------------------
    # NOUVEAU : Ajustement des timings pour lisibilité
    # ---------------------------------------------------------------------------

    def _adjust_block_timings(self, blocks: List[SRTBlock]) -> List[SRTBlock]:
        """
        Ajuste les timings des blocs pour améliorer la lisibilité :
        1. Garantir une durée minimale (MIN_SUBTITLE_DURATION_MS)
        2. Ajouter un overlap entre blocs consécutifs (SUBTITLE_OVERLAP_MS)
        
        Args:
            blocks: Liste des blocs SRT bruts
            
        Returns:
            Liste des blocs SRT avec timings ajustés
        """
        if not blocks:
            return blocks
        
        adjusted_blocks = []
        
        for i, block in enumerate(blocks):
            start_ms = block.start_ms
            end_ms = block.end_ms
            
            # 1. Garantir durée minimale
            duration = end_ms - start_ms
            if duration < self.MIN_SUBTITLE_DURATION_MS:
                end_ms = start_ms + self.MIN_SUBTITLE_DURATION_MS
                logger.debug(
                    "SRT: durée ajustée pour bloc %d : %d ms → %d ms",
                    block.sequence, duration, self.MIN_SUBTITLE_DURATION_MS
                )
            
            # 2. Éviter chevauchement excessif avec le bloc suivant
            if i + 1 < len(blocks):
                next_start = blocks[i + 1].start_ms
                max_end = next_start - self.SUBTITLE_OVERLAP_MS
                
                # Si le end_ms ajusté dépasse le prochain bloc, limiter
                if end_ms > max_end:
                    end_ms = max_end
                    logger.debug(
                        "SRT: end_ms limité pour bloc %d pour éviter chevauchement : %d ms",
                        block.sequence, end_ms
                    )
            
            adjusted_blocks.append(SRTBlock(
                sequence=block.sequence,
                start_ms=start_ms,
                end_ms=end_ms,
                lines=block.lines
            ))
        
        logger.info(
            "SRT: timings ajustés — %d blocs, durée moy. %.1f s",
            len(adjusted_blocks),
            sum(b.end_ms - b.start_ms for b in adjusted_blocks) / len(adjusted_blocks) / 1000
            if adjusted_blocks else 0
        )
        
        return adjusted_blocks

    # ---------------------------------------------------------------------------
    # _group_words
    # ---------------------------------------------------------------------------

    def _group_words(self, timings: List[WordTiming]) -> List[SRTBlock]:
        """
        Regroupe la liste de WordTiming en blocs SRT respectant :
        - ≤ MAX_LINES_PER_BLOCK (2) lignes par bloc
        - ≤ MAX_CHARS_PER_LINE (42) caractères par ligne

        Algorithme :
        1. Initialiser current_line = "", current_block_lines = [],
           block_start_ms = first word's offset_ms
        2. Pour chaque mot :
           a. Tenter d'ajouter le mot à current_line
           b. Si current_line + " " + mot > 42 chars → nouvelle ligne
           c. Si current_block_lines atteint 2 lignes → fermer le bloc et en
              ouvrir un nouveau
        3. Vider les mots restants dans un dernier bloc
        4. end_ms d'un bloc = start_ms du bloc suivant (ou offset + duration
           du dernier mot)

        Returns:
            Liste de SRTBlock ordonnés.
        """
        if not timings:
            return []

        blocks: List[SRTBlock] = []
        current_line: str = ""
        current_block_lines: List[str] = []
        block_start_ms: int = timings[0].offset_ms
        last_word: WordTiming = timings[-1]

        def _flush_line() -> None:
            """Valide la ligne courante dans le bloc courant."""
            nonlocal current_line
            if current_line:
                current_block_lines.append(current_line.strip())
                current_line = ""

        def _flush_block(end_ms: int) -> None:
            """Crée un nouveau SRTBlock et réinitialise l'état du bloc."""
            nonlocal block_start_ms, current_block_lines
            _flush_line()
            if current_block_lines:
                blocks.append(SRTBlock(
                    sequence=len(blocks) + 1,
                    start_ms=block_start_ms,
                    end_ms=end_ms,
                    lines=list(current_block_lines),
                ))
                current_block_lines = []

        for i, wt in enumerate(timings):
            word = wt.word.strip()
            if not word:
                continue

            # Calculer la ligne candidate
            candidate = f"{current_line} {word}".strip() if current_line else word

            if len(candidate) <= self.MAX_CHARS_PER_LINE:
                # Le mot tient sur la ligne courante
                current_line = candidate
            else:
                # Le mot ne tient pas → fermer la ligne courante
                _flush_line()

                if len(current_block_lines) >= self.MAX_LINES_PER_BLOCK:
                    # Le bloc est plein → le fermer et en démarrer un nouveau
                    _flush_block(end_ms=wt.offset_ms)
                    block_start_ms = wt.offset_ms

                # Si le mot seul dépasse MAX_CHARS_PER_LINE, on le tronque
                # (ne devrait pas arriver avec du texte naturel)
                current_line = word[:self.MAX_CHARS_PER_LINE]

        # Fermer le dernier bloc avec la fin du dernier mot
        final_end_ms = last_word.offset_ms + last_word.duration_ms
        _flush_block(end_ms=final_end_ms)

        return blocks

    # ---------------------------------------------------------------------------
    # _format_timestamp
    # ---------------------------------------------------------------------------

    @staticmethod
    def _format_timestamp(ms: int) -> str:
        """
        Convertit un nombre de millisecondes en timestamp SRT.

        Format : HH:MM:SS,mmm

        Exemple :
            _format_timestamp(1500)   → "00:00:01,500"
            _format_timestamp(90500)  → "00:01:30,500"
            _format_timestamp(3661000) → "01:01:01,000"
        """
        ms = max(0, ms)
        hours = ms // 3_600_000
        minutes = (ms % 3_600_000) // 60_000
        seconds = (ms % 60_000) // 1_000
        millis = ms % 1_000
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"
