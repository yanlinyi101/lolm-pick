import '../models/hero.dart';

/// Matches free-form recognized speech text against the hero roster.
/// Strategy: scan the text for any hero's Chinese name as a substring,
/// in left-to-right order, de-duplicating by hero id (first occurrence wins).
class HeroMatcher {
  final List<Hero> heroes;
  HeroMatcher(this.heroes);

  List<String> match(String spoken) {
    final text = spoken.replaceAll(RegExp(r'\s+'), '');
    // Collect (index, heroId) for each name found, then order by position.
    final found = <({int index, String id})>[];
    for (final h in heroes) {
      if (h.nameZh.isEmpty) continue;
      final idx = text.indexOf(h.nameZh);
      if (idx >= 0) {
        found.add((index: idx, id: h.heroId));
      }
    }
    found.sort((a, b) => a.index.compareTo(b.index));
    final seen = <String>{};
    final result = <String>[];
    for (final f in found) {
      if (seen.add(f.id)) result.add(f.id);
    }
    return result;
  }
}
