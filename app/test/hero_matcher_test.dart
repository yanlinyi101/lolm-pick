import 'package:flutter_test/flutter_test.dart';
import 'package:lolmpick/models/hero.dart';
import 'package:lolmpick/services/hero_matcher.dart';

final _heroes = [
  const Hero(heroId: '10001', nameZh: '盖伦', title: '', alias: 'gailun', roles: [], avatarUrl: ''),
  const Hero(heroId: '10016', nameZh: '赵信', title: '', alias: 'zhaoxin', roles: [], avatarUrl: ''),
  const Hero(heroId: '10059', nameZh: '李青', title: '', alias: 'liqing', roles: [], avatarUrl: ''),
];

void main() {
  final matcher = HeroMatcher(_heroes);

  test('matches exact Chinese names in a spoken phrase', () {
    final ids = matcher.match('盖伦 赵信');
    expect(ids, containsAll(['10001', '10016']));
  });

  test('matches a single name', () {
    expect(matcher.match('李青'), ['10059']);
  });

  test('ignores unknown words', () {
    expect(matcher.match('盖伦 随便说点别的'), ['10001']);
  });

  test('deduplicates repeated names preserving first-seen order', () {
    expect(matcher.match('盖伦 盖伦 赵信'), ['10001', '10016']);
  });

  test('returns empty for no match', () {
    expect(matcher.match('完全不相关'), isEmpty);
  });
}
