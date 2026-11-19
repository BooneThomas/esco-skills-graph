// Pure helpers for the "my skills" list. State updates in React must create a NEW
// array (never push/splice the old one), otherwise React does not see the change.
import type { SkillBase } from '../types';

/** Add a skill at the end, unless it is already in the list (compared by URI). */
export function addSkill(list: SkillBase[], skill: SkillBase): SkillBase[] {
  return list.some((s) => s.uri === skill.uri) ? list : [...list, skill];
}

/** Remove the skill with this URI. */
export function removeSkill(list: SkillBase[], uri: string): SkillBase[] {
  return list.filter((s) => s.uri !== uri);
}
