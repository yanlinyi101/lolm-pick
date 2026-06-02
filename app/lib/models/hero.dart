class Hero {
  final String heroId;
  final String nameZh;
  final String title;
  final String alias;
  final List<String> roles;
  final String avatarUrl;

  const Hero({
    required this.heroId,
    required this.nameZh,
    required this.title,
    required this.alias,
    required this.roles,
    required this.avatarUrl,
  });

  factory Hero.fromJson(Map<String, dynamic> j) => Hero(
        heroId: j['hero_id'] as String,
        nameZh: j['name_zh'] as String,
        title: j['title'] as String? ?? '',
        alias: j['alias'] as String? ?? '',
        roles: (j['roles'] as List<dynamic>? ?? []).map((e) => e as String).toList(),
        avatarUrl: j['avatar_url'] as String? ?? '',
      );
}
