# Copyright © 2026 2351485 ALBERTA INC.
# SPDX-License-Identifier: AGPL-3.0-only
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    description: str
    tags: Tuple[str, ...]
    instructions: str

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Skill":
        """From dict — returns cls(id=d['id'], name=d['name'], description=d['descriptio....
        Returns: cls(id=d['id'], name=d['name'], description=d['description'], tags=tuple(d.get('tags'....
        Calls: cls(), tuple(), d.get().
        Parameters: d (Dict[str, Any])."""
        return cls(
            id=d["id"],
            name=d["name"],
            description=d["description"],
            tags=tuple(d.get("tags", ())),
            instructions=d["instructions"],
        )


class SkillRegistry:
    def __init__(self, skills: Optional[Iterable[Skill]] = None) -> None:
        """Initialise a SkillRegistry instance.
        Raises: ValueError.
        Calls: ValueError().
        Parameters: skills (Optional[Iterable[Skill]]), default None."""
        self._skills: Dict[str, Skill] = {}
        if skills is not None:
            for skill in skills:
                if skill.id in self._skills:
                    raise ValueError(f"Duplicate skill id detected: {skill.id}")
                self._skills[skill.id] = skill

    @classmethod
    def load(cls, data_dir: Union[str, Path]) -> "SkillRegistry":
        """Load — returns cls(loaded_skills).
        Returns: cls(loaded_skills).
        Raises: ValueError.
        Side effects: file I/O.
        Calls: Path(), sorted(), cls(), target_dir.glob(), isinstance().
        Parameters: data_dir (Union[str, Path])."""
        target_dir = Path(data_dir)
        json_files = sorted(target_dir.glob("*.json"))
        loaded_skills: List[Skill] = []

        for json_path in json_files:
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as exc:
                raise ValueError(
                    f"Malformed JSON in skill file {json_path.name}: {exc}"
                ) from exc

            if not isinstance(data, list):
                raise ValueError(
                    f"Invalid content in skill file {json_path.name}: top-level element must be a list"
                )

            for item in data:
                try:
                    loaded_skills.append(Skill.from_dict(item))
                except Exception as exc:
                    raise ValueError(
                        f"Malformed skill entry in file {json_path.name}: {exc}"
                    ) from exc

        return cls(loaded_skills)

    @classmethod
    def load_default(cls) -> "SkillRegistry":
        """Load default — returns cls.load(default_dir).
        Returns: cls.load(default_dir).
        Calls: cls.load(), Path()."""
        default_dir = Path(__file__).parent / "data"
        return cls.load(default_dir)

    def get(self, skill_id: str) -> Optional[Skill]:
        """Get — returns self._skills.get(skill_id).
        Returns: self._skills.get(skill_id).
        Calls: self._skills.get().
        Parameters: skill_id (str)."""
        return self._skills.get(skill_id)

    def require(self, skill_id: str) -> Skill:
        """Require — returns self._skills[skill_id].
        Returns: self._skills[skill_id].
        Raises: KeyError.
        Calls: KeyError().
        Parameters: skill_id (str)."""
        if skill_id not in self._skills:
            raise KeyError(f"Skill not found in registry: {skill_id}")
        return self._skills[skill_id]

    def search(self, query: str) -> List[Skill]:
        """Search — works through lower().
        Returns: results; list(self._skills.values()).
        Calls: lower(), self._skills.values(), list(), any(), query.strip().
        Parameters: query (str)."""
        stripped = query.strip().lower()
        if not stripped:
            return list(self._skills.values())

        results: List[Skill] = []
        for skill in self._skills.values():
            match_name = stripped in skill.name.lower()
            match_desc = stripped in skill.description.lower()
            match_tags = any(stripped in tag.lower() for tag in skill.tags)
            if match_name or match_desc or match_tags:
                results.append(skill)
        return results

    def list(self, tags: Optional[Iterable[str]] = None) -> List[Skill]:
        """List — works through self._skills.values().
        Returns: results; list(self._skills.values()).
        Calls: self._skills.values(), list(), t.lower(), target_tags.isdisjoint(), results.append().
        Parameters: tags (Optional[Iterable[str]]), default None."""
        if tags is None:
            return list(self._skills.values())

        target_tags = {t.lower() for t in tags}
        if not target_tags:
            return list(self._skills.values())

        results: List[Skill] = []
        for skill in self._skills.values():
            skill_tag_set = {t.lower() for t in skill.tags}
            if not target_tags.isdisjoint(skill_tag_set):
                results.append(skill)
        return results

    def count(self) -> int:
        """Count — returns len(self._skills).
        Returns: len(self._skills).
        Calls: len()."""
        return len(self._skills)

    def __len__(self) -> int:
        """Len — the __len__ special method of SkillRegistry.
        Returns: self.count().
        Calls: self.count()."""
        return self.count()

    def __contains__(self, skill_id: object) -> bool:
        """Contains — the __contains__ special method of SkillRegistry.
        Returns: skill_id in self._skills.
        Parameters: skill_id (object)."""
        return skill_id in self._skills

    def ids(self) -> List[str]:
        """Ids — returns sorted(self._skills.keys()).
        Returns: sorted(self._skills.keys()).
        Calls: sorted(), self._skills.keys()."""
        return sorted(self._skills.keys())
