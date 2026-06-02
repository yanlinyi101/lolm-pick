import 'dart:convert';
import 'package:http/http.dart' as http;

import '../models/hero.dart';
import '../models/recommendation.dart';

class ApiException implements Exception {
  final String message;
  ApiException(this.message);
  @override
  String toString() => 'ApiException: $message';
}

class ApiClient {
  final String baseUrl;
  final http.Client httpClient;

  ApiClient({required this.baseUrl, http.Client? httpClient})
      : httpClient = httpClient ?? http.Client();

  Future<List<Hero>> fetchHeroes() async {
    final resp = await httpClient.get(Uri.parse('$baseUrl/heroes'));
    if (resp.statusCode != 200) {
      throw ApiException('fetchHeroes failed: ${resp.statusCode}');
    }
    final list = jsonDecode(utf8.decode(resp.bodyBytes)) as List<dynamic>;
    return list.map((e) => Hero.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<Recommendation>> recommend({
    required List<String> enemyHeroes,
    int? role,
    int? tier,
    int? limit,
    String? deviceToken,
  }) async {
    final resp = await httpClient.post(
      Uri.parse('$baseUrl/picks/recommend'),
      headers: {'content-type': 'application/json'},
      body: jsonEncode({
        'enemy_heroes': enemyHeroes,
        if (role != null) 'role': role,
        if (tier != null) 'tier': tier,
        if (limit != null) 'limit': limit,
        if (deviceToken != null) 'device_token': deviceToken,
      }),
    );
    if (resp.statusCode != 200) {
      throw ApiException('recommend failed: ${resp.statusCode}');
    }
    final body = jsonDecode(utf8.decode(resp.bodyBytes)) as Map<String, dynamic>;
    final recs = body['recommendations'] as List<dynamic>;
    return recs.map((e) => Recommendation.fromJson(e as Map<String, dynamic>)).toList();
  }
}
