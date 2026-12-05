import 'package:flutter/material.dart';

enum DroneCategory { survey, spraying, both }

class DroneSpecItem {
  final IconData icon;
  final String value;
  final String label;

  const DroneSpecItem({
    required this.icon,
    required this.value,
    required this.label,
  });
}

class DroneTypeInfo {
  final DroneCategory category;
  final String name;
  final String shortName;
  final String subtitle;
  final String glbAsset;
  final String? iconAsset;
  final IconData? fallbackIcon;
  final List<DroneSpecItem> specs;

  const DroneTypeInfo({
    required this.category,
    required this.name,
    required this.shortName,
    required this.subtitle,
    required this.glbAsset,
    this.iconAsset,
    this.fallbackIcon,
    required this.specs,
  });

  static const survey = DroneTypeInfo(
    category: DroneCategory.survey,
    name: 'Monitoring Drone',
    shortName: 'Monitoring',
    subtitle: 'Crop Monitoring & Mapping',
    glbAsset: 'assets/f450_drone.glb',
    iconAsset: 'assets/quadcopter_icon.png',
    specs: [
      DroneSpecItem(
        icon: Icons.photo_camera_outlined,
        value: '720p',
        label: '720p Camera',
      ),
      DroneSpecItem(
        icon: Icons.sensors_rounded,
        value: '1 km',
        label: 'FlySky FS-i6',
      ),
      DroneSpecItem(
        icon: Icons.schedule_rounded,
        value: '10 min',
        label: '10 min Flight',
      ),
    ],
  );

  static const spraying = DroneTypeInfo(
    category: DroneCategory.spraying,
    name: 'Spraying Drone',
    shortName: 'Spraying',
    subtitle: 'Precision Crop Spraying',
    glbAsset: 'assets/spraying_drone.glb',
    iconAsset: 'assets/hexcopter_icon.png',
    specs: [
      DroneSpecItem(
        icon: Icons.water_drop_outlined,
        value: '16 L',
        label: 'Tank Capacity',
      ),
      DroneSpecItem(
        icon: Icons.sensors_rounded,
        value: '8 km',
        label: 'Operating Range',
      ),
      DroneSpecItem(
        icon: Icons.schedule_rounded,
        value: '30 min',
        label: 'Flight Time',
      ),
    ],
  );

  static const both = DroneTypeInfo(
    category: DroneCategory.both,
    name: 'Monitoring + Spraying',
    shortName: 'Both',
    subtitle: 'Full-cycle mapping & precision spray',
    glbAsset: 'assets/f450_drone.glb',
    iconAsset: 'assets/quadcopter_icon.png',
    specs: [
      DroneSpecItem(
        icon: Icons.apps_rounded,
        value: '720p + 16L',
        label: 'Dual Kit',
      ),
      DroneSpecItem(
        icon: Icons.sensors_rounded,
        value: '1 km',
        label: 'FS-i6 Range',
      ),
      DroneSpecItem(
        icon: Icons.schedule_rounded,
        value: '40 min',
        label: 'Combined',
      ),
    ],
  );

  static DroneTypeInfo fromCategory(DroneCategory category) {
    switch (category) {
      case DroneCategory.survey:
        return survey;
      case DroneCategory.spraying:
        return spraying;
      case DroneCategory.both:
        return both;
    }
  }
}