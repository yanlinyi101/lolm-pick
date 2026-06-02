class Matchup {
  final String enemyHeroId;
  final double winRate;
  final int sampleSize;

  const Matchup({required this.enemyHeroId, required this.winRate, required this.sampleSize});

  factory Matchup.fromJson(Map<String, dynamic> j) => Matchup(
        enemyHeroId: j['enemy_hero_id'] as String,
        winRate: (j['win_rate'] as num).toDouble(),
        sampleSize: (j['sample_size'] as num).toInt(),
      );
}

class Recommendation {
  final String heroId;
  final String nameZh;
  final String avatarUrl;
  final double finalScore;
  final double counterScore;
  final double winrateScore;
  final List<Matchup> matchups;

  const Recommendation({
    required this.heroId,
    required this.nameZh,
    required this.avatarUrl,
    required this.finalScore,
    required this.counterScore,
    required this.winrateScore,
    required this.matchups,
  });

  factory Recommendation.fromJson(Map<String, dynamic> j) => Recommendation(
        heroId: j['hero_id'] as String,
        nameZh: j['name_zh'] as String,
        avatarUrl: j['avatar_url'] as String? ?? '',
        finalScore: (j['final_score'] as num).toDouble(),
        counterScore: (j['counter_score'] as num).toDouble(),
        winrateScore: (j['winrate_score'] as num).toDouble(),
        matchups: (j['matchups'] as List<dynamic>? ?? [])
            .map((e) => Matchup.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}
