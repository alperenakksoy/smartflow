"""
utils/taxonomy_types.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
General-purpose taxonomy definition and prompt-building utilities.

Design goals
------------
* Zero dependency on SmartFlow — usable in any LLM classification project.
* Separation of concerns: taxonomy definition (data) vs classification logic.
* Three layers of context per category:
    1. description      — what this category means (always present)
    2. examples         — real complaint/text examples (optional, for confounded classes)
    3. distinguishing   — explicit contrast with the most common confounders (optional)
* Two classification modes supported:
    1. Flat    — single LLM call over the full category list
    2. Grouped — stage-1 selects a group; stage-2 selects within that group

Typical usage
-------------
    from utils.taxonomy_types import TaxonomyCategory, TaxonomyGroup, Taxonomy

    # Define categories
    cats = [
        TaxonomyCategory(
            name="Written notification about debt",
            description="The collector failed to send the required written notice...",
            examples=[
                "I never received any letter about this debt; they just started calling.",
            ],
            distinguishing="Unlike 'Disclosure verification of debt' (where the consumer "
                           "asks for proof), here the collector never sent the initial notice.",
            group="DEBT_VALIDITY",
        ),
        ...
    ]

    # Define groups (optional, for hierarchical mode)
    groups = [
        TaxonomyGroup(
            name="DEBT_VALIDITY",
            description="Whether the debt itself is legitimate, properly documented, or owed.",
            category_names=["Written notification about debt", ...],
        ),
        ...
    ]

    taxonomy = Taxonomy(cats, groups)
    flat_str    = taxonomy.flat_prompt_section(cat_names)
    group_str   = taxonomy.group_prompt_section()
    sublist_str = taxonomy.flat_prompt_section(taxonomy.group_categories("DEBT_VALIDITY"))
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# Data classes
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class TaxonomyCategory:
    """A single leaf-level category in the taxonomy.

    Parameters
    ----------
    name:
        The canonical label exactly as it appears in the dataset / prompt list.
    description:
        One to three sentences explaining what complaints belong here.
    examples:
        Optional list of representative complaint snippets (≤ 2 recommended).
        Use for categories that are frequently confused with their neighbours.
    distinguishing:
        Optional one-sentence contrast with the most common confounders.
        Shown in the prompt as a "NOTE:" addendum.
    group:
        Optional group key (matches TaxonomyGroup.name) used in hierarchical mode.
    """
    name:           str
    description:    str
    examples:       list[str]    = field(default_factory=list)
    distinguishing: Optional[str] = None
    group:          Optional[str] = None


@dataclass
class TaxonomyGroup:
    """A cluster of related categories used in stage-1 of hierarchical mode.

    Parameters
    ----------
    name:
        Short uppercase key, e.g. "DEBT_VALIDITY".
    description:
        One sentence describing what kind of complaint belongs to this group.
        This is shown to the LLM in stage-1.
    category_names:
        Ordered list of TaxonomyCategory.name values that belong here.
    """
    name:           str
    description:    str
    category_names: list[str] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# Taxonomy container
# ─────────────────────────────────────────────────────────────────────────────

class Taxonomy:
    """Container that holds categories and optional groups, and provides
    prompt-building helpers for both flat and hierarchical classification.

    Parameters
    ----------
    categories:
        All leaf-level TaxonomyCategory objects.
    groups:
        Optional list of TaxonomyGroup objects for hierarchical mode.
    """

    def __init__(
        self,
        categories: list[TaxonomyCategory],
        groups:     Optional[list[TaxonomyGroup]] = None,
    ) -> None:
        self._cats:   dict[str, TaxonomyCategory] = {c.name: c for c in categories}
        self._groups: dict[str, TaxonomyGroup]    = (
            {g.name: g for g in groups} if groups else {}
        )

    # ── public API ────────────────────────────────────────────────────────────

    @property
    def category_names(self) -> list[str]:
        """All category names in insertion order."""
        return list(self._cats.keys())

    @property
    def group_names(self) -> list[str]:
        """All group names in insertion order."""
        return list(self._groups.keys())

    def group_categories(self, group_name: str) -> list[str]:
        """Return the category names belonging to *group_name*."""
        g = self._groups.get(group_name)
        if g is None:
            raise KeyError(f"Unknown group: {group_name!r}")
        return g.category_names

    # ── prompt builders ───────────────────────────────────────────────────────

    def flat_prompt_section(
        self,
        category_names: Optional[list[str]] = None,
        include_examples: bool = True,
        include_distinguishing: bool = True,
    ) -> str:
        """Build the bullet-list section injected into a selection prompt.

        Each line has the format::

            - Category Name: description [NOTE: distinguishing]
              Examples: "example 1" | "example 2"

        Parameters
        ----------
        category_names:
            Subset of names to render. Defaults to all categories.
        include_examples:
            Whether to append the ``Examples:`` line when available.
        include_distinguishing:
            Whether to append the ``NOTE:`` clause when available.
        """
        names = category_names if category_names is not None else self.category_names
        lines: list[str] = []
        for name in names:
            cat = self._cats.get(name)
            if cat is None:
                lines.append(f"- {name}")
                continue

            line = f"- {cat.name}: {cat.description}"

            if include_distinguishing and cat.distinguishing:
                line += f"  NOTE: {cat.distinguishing}"

            if include_examples and cat.examples:
                ex_str = " | ".join(f'"{e}"' for e in cat.examples)
                line += f'\n  Examples: {ex_str}'

            lines.append(line)
        return "\n".join(lines)

    def group_prompt_section(self) -> str:
        """Build the bullet-list section for stage-1 group selection.

        Each line has the format::

            - GROUP_NAME: description

        Returns an empty string if no groups are defined.
        """
        if not self._groups:
            return ""
        lines = [
            f"- {g.name}: {g.description}"
            for g in self._groups.values()
        ]
        return "\n".join(lines)

    def resolve_group(self, group_key: str) -> Optional[TaxonomyGroup]:
        """Return the TaxonomyGroup for *group_key*, or None if unknown."""
        return self._groups.get(group_key)


# ─────────────────────────────────────────────────────────────────────────────
# Convenience: build from plain dicts (for config-file-driven taxonomies)
# ─────────────────────────────────────────────────────────────────────────────

def taxonomy_from_dict(
    category_dicts: list[dict],
    group_dicts:    Optional[list[dict]] = None,
) -> Taxonomy:
    """Build a Taxonomy from plain Python dicts (e.g. loaded from JSON/YAML).

    Each category dict must have at minimum ``name`` and ``description`` keys.
    Optional keys: ``examples`` (list[str]), ``distinguishing`` (str), ``group`` (str).

    Each group dict must have ``name``, ``description``, and ``category_names`` keys.

    Example
    -------
    ::

        taxonomy = taxonomy_from_dict(
            category_dicts=[
                {"name": "Foo", "description": "...", "examples": ["e1"]},
                {"name": "Bar", "description": "...", "group": "GRP1"},
            ],
            group_dicts=[
                {"name": "GRP1", "description": "...", "category_names": ["Bar"]},
            ],
        )
    """
    cats = [
        TaxonomyCategory(
            name           = d["name"],
            description    = d["description"],
            examples       = d.get("examples", []),
            distinguishing = d.get("distinguishing"),
            group          = d.get("group"),
        )
        for d in category_dicts
    ]
    groups = None
    if group_dicts:
        groups = [
            TaxonomyGroup(
                name           = d["name"],
                description    = d["description"],
                category_names = d.get("category_names", []),
            )
            for d in group_dicts
        ]
    return Taxonomy(cats, groups)
