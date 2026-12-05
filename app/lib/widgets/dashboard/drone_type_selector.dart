import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../models/drone_type.dart';

class DroneTypeSelector extends StatelessWidget {
  final DroneCategory selectedCategory;
  final ValueChanged<DroneCategory> onSelected;

  const DroneTypeSelector({
    super.key,
    required this.selectedCategory,
    required this.onSelected,
  });

  static const _categories = [
    (DroneCategory.survey, DroneTypeInfo.survey),
    (DroneCategory.spraying, DroneTypeInfo.spraying),
    (DroneCategory.both, DroneTypeInfo.both),
  ];

  Alignment get _indicatorAlignment {
    switch (selectedCategory) {
      case DroneCategory.survey:
        return Alignment.centerLeft;
      case DroneCategory.spraying:
        return Alignment.center;
      case DroneCategory.both:
        return Alignment.centerRight;
    }
  }

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(20),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
        child: Container(
          height: 54,
          padding: const EdgeInsets.all(5),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(20),
            // Translucent frosted glass surface
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                Colors.white.withValues(alpha: 0.65),
                Colors.white.withValues(alpha: 0.35),
              ],
            ),
            // Specular rim border essential for glassmorphism
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.75),
              width: 1.2,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.06),
                blurRadius: 20,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: LayoutBuilder(
            builder: (context, constraints) {
              const gap = 6.0;
              final tabWidth = (constraints.maxWidth - (gap * 2)) / 3;

              return Stack(
                children: [
                  // 1. Sliding active glass pill
                  AnimatedAlign(
                    duration: const Duration(milliseconds: 320),
                    curve: Curves.easeOutExpo,
                    alignment: _indicatorAlignment,
                    child: Container(
                      width: tabWidth,
                      height: double.infinity,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(15),
                        gradient: const LinearGradient(
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                          colors: [
                            Color(0xFF0A66FF),
                            Color(0xFF0048C4),
                          ],
                        ),
                        border: Border.all(
                          color: Colors.white.withValues(alpha: 0.35),
                          width: 1,
                        ),
                        boxShadow: [
                          BoxShadow(
                            color: const Color(0xFF0057E7).withValues(alpha: 0.32),
                            blurRadius: 12,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                    ),
                  ),

                  // 2. Interactive foreground tabs
                  Row(
                    children: [
                      for (int i = 0; i < _categories.length; i++) ...[
                        if (i > 0) const SizedBox(width: gap),
                        Expanded(
                          child: _SelectorTab(
                            info: _categories[i].$2,
                            isSelected: selectedCategory == _categories[i].$1,
                            onTap: () {
                              if (selectedCategory != _categories[i].$1) {
                                HapticFeedback.selectionClick();
                                onSelected(_categories[i].$1);
                              }
                            },
                          ),
                        ),
                      ],
                    ],
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

class _SelectorTab extends StatelessWidget {
  final DroneTypeInfo info;
  final bool isSelected;
  final VoidCallback onTap;

  const _SelectorTab({
    required this.info,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final targetColor = isSelected ? Colors.white : const Color(0xFF191B24);

    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Center(
        child: TweenAnimationBuilder<Color?>(
          duration: const Duration(milliseconds: 240),
          curve: Curves.easeOutCubic,
          tween: ColorTween(end: targetColor),
          builder: (context, animatedColor, _) {
            final color = animatedColor ?? targetColor;

            return AnimatedScale(
              scale: isSelected ? 1.03 : 1.0,
              duration: const Duration(milliseconds: 240),
              curve: Curves.easeOutBack,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 6),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    if (info.iconAsset != null)
                      ColorFiltered(
                        colorFilter: ColorFilter.mode(color, BlendMode.srcIn),
                        child: Image.asset(
                          info.iconAsset!,
                          width: 18,
                          height: 18,
                        ),
                      )
                    else
                      Icon(info.fallbackIcon, size: 18, color: color),
                    const SizedBox(width: 6),
                    Flexible(
                      child: Text(
                        info.shortName,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontSize: 13.5,
                          fontWeight:
                              isSelected ? FontWeight.w700 : FontWeight.w600,
                          letterSpacing: -0.2,
                          color: color,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}