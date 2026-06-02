import 'package:flutter_test/flutter_test.dart';
import 'package:lolmpick/models/hero.dart';
import 'package:lolmpick/models/recommendation.dart';

void main() {
  test('Hero.fromJson maps fields', () {
    final h = Hero.fromJson({
      'hero_id': '10001', 'name_zh': '盖伦', 'title': '德玛西亚之力',
      'alias': 'gailun', 'roles': ['战士'], 'avatar_url': 'http://x/g.png',
    });
    expect(h.heroId, '10001');
    expect(h.nameZh, '盖伦');
    expect(h.alias, 'gailun');
    expect(h.roles, ['战士']);
    expect(h.avatarUrl, 'http://x/g.png');
  });

  test('Recommendation.fromJson maps fields and matchups', () {
    final r = Recommendation.fromJson({
      'hero_id': '10049', 'name_zh': '希瓦娜', 'avatar_url': 'http://x/s.png',
      'final_score': 0.5832, 'counter_score': 0.6103, 'winrate_score': 0.5198,
      'matchups': [
        {'enemy_hero_id': '10001', 'win_rate': 0.6103, 'sample_size': 195},
      ],
    });
    expect(r.heroId, '10049');
    expect(r.finalScore, closeTo(0.5832, 1e-9));
    expect(r.matchups.length, 1);
    expect(r.matchups.first.enemyHeroId, '10001');
    expect(r.matchups.first.sampleSize, 195);
  });
}
