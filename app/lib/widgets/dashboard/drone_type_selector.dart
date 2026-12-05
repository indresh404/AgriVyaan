import 'package:flutter/material.dart';
import '../../models/drone_type.dart';
import 'glass_container.dart';

class DroneTypeSelector extends StatelessWidget {
  final DroneCategory selectedCategory;
  final ValueChanged<DroneCategory> onSelected;

  const DroneTypeSelector({
    super.key,
    required this.selectedCategory,
    required this.onSelected,
  });

  @override
  Widget build(BuildContext context) {
    return GlassContainer(
      borderRadius: 999,
      padding: const EdgeInsets.all(5),
      backgroundColor: Colors.white.withValues(alpha: 0.62),
      child: Row(
        children: [
          Expanded(
            child: _SelectorTab(
              info: DroneTypeInfo.survey,
              isSelected: selectedCategory == DroneCategory.survey,
              onTap: () => onSelected(DroneCategory.survey),
            ),
          ),
          const SizedBox(width: 6),
          Expanded(
            child: _SelectorTab(
              info: DroneTypeInfo.spraying,
              isSelected: selectedCategory == DroneCategory.spraying,
              onTap: () => onSelected(DroneCategory.spraying),
            ),
          ),
        ],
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
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 220),
        curve: Curves.easeOutCubic,
        padding: const EdgeInsets.symmetric(vertical: 11, horizontal: 12),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(999),
          gradient: isSelected
              ? const LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color(0xFF0057E7), Color(0xFF0042B3)],
                )
              : null,
          color: isSelected ? null : Colors.transparent,
          boxShadow: isSelected
              ? [
                  BoxShadow(
                    color: const Color(0xFF0057E7).withValues(alpha: 0.28),
                    blurRadius: 12,
                    offset: const Offset(0, 4),
                  ),
                ]
              : null,
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              info.icon,
              size: 18,
              color: isSelected ? Colors.white : const Color(0xFF191B24),
            ),
            const SizedBox(width: 7),
            Flexible(
              child: Text(
                info.shortName,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 13.5,
                  fontWeight: FontWeight.w600,
                  color: isSelected ? Colors.white : const Color(0xFF191B24),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
