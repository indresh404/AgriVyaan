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
    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(26),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 20,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(26),
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
          child: Container(
            height: 90,
            padding: const EdgeInsets.all(5),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(26),
              // Translucent frosted glass surface
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  Colors.white.withValues(alpha: 0.72),
                  Colors.white.withValues(alpha: 0.42),
                ],
              ),
              // Specular rim border essential for glassmorphism
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.8),
                width: 1.3,
              ),
            ),
            child: LayoutBuilder(
              builder: (context, constraints) {
                const gap = 6.0;
                final tabWidth = (constraints.maxWidth - (gap * 2)) / 3;

                return Stack(
                  children: [
                    // 1. Sliding active glass pill
                    AnimatedAlign(
                      duration: const Duration(milliseconds: 350),
                      curve: Curves.easeOutCubic,
                      alignment: _indicatorAlignment,
                      child: Container(
                        width: tabWidth,
                        height: double.infinity,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(21),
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
                              color: const Color(0xFF0057E7)
                                  .withValues(alpha: 0.32),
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
                              isSelected:
                                  selectedCategory == _categories[i].$1,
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
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Center(
        child: TweenAnimationBuilder<double>(
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOutBack,
          tween: Tween<double>(end: isSelected ? 1.0 : 0.0),
          builder: (context, t, _) {
            final clampedT = t.clamp(0.0, 1.0);
            final color = Color.lerp(
              const Color(0xFF191B24),
              Colors.white,
              clampedT,
            )!;
            final iconScale = 1.0 + (0.08 * t);
            final iconOffsetY = -1.5 * t;

            return Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  // 38px Logo / Icon stacked above with subtle spring scale & lift
                  Transform.translate(
                    offset: Offset(0, iconOffsetY),
                    child: Transform.scale(
                      scale: iconScale,
                      child: info.iconAsset != null
                          ? ColorFiltered(
                              colorFilter:
                                  ColorFilter.mode(color, BlendMode.srcIn),
                              child: Image.asset(
                                info.iconAsset!,
                                width: 38,
                                height: 38,
                              ),
                            )
                          : Icon(
                              info.fallbackIcon,
                              size: 38,
                              color: color,
                            ),
                    ),
                  ),
                  const SizedBox(height: 5),
                  // Label underneath
                  Text(
                    info.shortName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 12.5,
                      fontWeight:
                          isSelected ? FontWeight.w700 : FontWeight.w600,
                      letterSpacing: -0.15,
                      color: color,
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}