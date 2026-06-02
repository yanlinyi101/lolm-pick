import 'package:flutter/material.dart';

import '../models/recommendation.dart';

class ResultScreen extends StatelessWidget {
  final List<Recommendation> recommendations;
  const ResultScreen({super.key, required this.recommendations});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('选人建议')),
      body: recommendations.isEmpty
          ? const Center(child: Text('暂无建议，请重试'))
          : ListView.separated(
              itemCount: recommendations.length,
              separatorBuilder: (_, __) => const Divider(height: 1),
              itemBuilder: (context, i) {
                final r = recommendations[i];
                return ListTile(
                  leading: CircleAvatar(
                    backgroundImage: r.avatarUrl.isNotEmpty ? NetworkImage(r.avatarUrl) : null,
                    child: r.avatarUrl.isEmpty ? Text('${i + 1}') : null,
                  ),
                  title: Text(r.nameZh),
                  subtitle: Text('克制 ${(r.counterScore * 100).toStringAsFixed(1)}%  '
                      '胜率 ${(r.winrateScore * 100).toStringAsFixed(1)}%'),
                  trailing: Text((r.finalScore * 100).toStringAsFixed(1),
                      style: const TextStyle(fontWeight: FontWeight.bold)),
                );
              },
            ),
    );
  }
}
