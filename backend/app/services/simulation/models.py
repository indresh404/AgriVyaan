"""Configuration and data models for the AgriVyaan Comparative Precision Agriculture Impact Simulator."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SimulationPreset(str, Enum):
    BALANCED = "balanced"
    HIGH_DISEASE_PRESSURE = "high_disease_pressure"
    SMALLHOLDER_CONSERVATIVE = "smallholder_conservative"
    LOW_QUALITY_STRESS = "low_quality_stress"


class DroneProfile(str, Enum):
    COMMERCIAL_AGRI = "commercial_agri"
    PROTOTYPE_F450 = "prototype_f450"


class DroneParams(BaseModel):
    """Configurable drone energy & payload assumptions.

    Separates commercial-grade deployment assumptions from the F450 3S 2200mAh
    prototype. Accounts for battery mass penalty on power consumption.
    """

    profile: DroneProfile = Field(default=DroneProfile.COMMERCIAL_AGRI)
    battery_voltage_v: float = Field(default=22.2, gt=0)  # 6S commercial default (F450 = 11.1V)
    battery_capacity_mah: float = Field(default=16000.0, gt=0)  # commercial 16Ah (F450 = 2200mAh)
    usable_battery_fraction: float = Field(default=0.80, gt=0.1, le=1.0)
    airframe_mass_kg: float = Field(default=6.5, gt=0.5)
    battery_mass_kg: float = Field(default=2.1, gt=0.1)
    ref_total_mass_kg: float = Field(default=8.6, gt=0.5)
    base_cruise_power_w: float = Field(default=850.0, gt=10.0)
    base_hover_power_w: float = Field(default=980.0, gt=10.0)
    cruise_speed_mps: float = Field(default=8.0, gt=0.5)
    scan_speed_mps: float = Field(default=7.0, gt=0.5)
    high_alt_swath_m: float = Field(default=22.0, gt=1.0)
    closeup_swath_m: float = Field(default=6.0, gt=0.5)
    required_overlap: float = Field(default=0.25, ge=0.0, lt=0.9)
    inspection_dwell_s: float = Field(default=10.0, ge=1.0)
    takeoff_landing_wh: float = Field(default=5.0, ge=0.0)
    rth_reserve_fraction: float = Field(default=0.15, ge=0.0, lt=0.5)
    spray_tank_capacity_l: float = Field(default=16.0, gt=0.5)

    @property
    def total_mass_kg(self) -> float:
        # Larger battery adds mass; power scales ~ (mass / ref_mass)^1.5
        scaled_batt_mass = self.battery_mass_kg * (self.battery_capacity_mah / 16000.0 if self.profile == DroneProfile.COMMERCIAL_AGRI else self.battery_capacity_mah / 2200.0)
        return self.airframe_mass_kg + max(0.1, scaled_batt_mass)

    @property
    def mass_power_factor(self) -> float:
        return (self.total_mass_kg / max(0.5, self.ref_total_mass_kg)) ** 1.5

    @property
    def cruise_power_w(self) -> float:
        return self.base_cruise_power_w * self.mass_power_factor

    @property
    def hover_power_w(self) -> float:
        return self.base_hover_power_w * self.mass_power_factor

    @property
    def nominal_wh(self) -> float:
        return (self.battery_voltage_v * self.battery_capacity_mah) / 1000.0

    @property
    def usable_wh(self) -> float:
        return self.nominal_wh * self.usable_battery_fraction

    @property
    def mission_budget_wh(self) -> float:
        return self.usable_wh * (1.0 - self.rth_reserve_fraction)


class TreatmentParams(BaseModel):
    """Configurable conventional blanket vs. targeted spraying assumptions."""

    water_rate_l_per_ha: float = Field(default=200.0, gt=0)
    pesticide_rate_l_per_ha: float = Field(default=1.5, gt=0)
    pesticide_cost_per_l_inr: float = Field(default=1400.0, ge=0)
    operational_cost_per_ha_inr: float = Field(default=950.0, ge=0)
    buffer_m: float = Field(default=4.0, ge=0.0)
    min_spray_width_m: float = Field(default=4.0, gt=0.0)
    overlap_inefficiency_factor: float = Field(default=1.08, ge=1.0, le=2.0)
    widespread_blanket_threshold: float = Field(default=0.65, ge=0.3, le=0.95)


class SimulationConfig(BaseModel):
    scenario_count: int = Field(default=1000, ge=1, le=10000)
    seed: int = Field(default=42)
    preset: SimulationPreset = Field(default=SimulationPreset.BALANCED)
    field_size_min_ha: float = Field(default=0.40, gt=0.05, le=20.0)
    field_size_max_ha: float = Field(default=4.00, gt=0.05, le=50.0)
    cell_size_m: float = Field(default=5.0, ge=2.0, le=20.0)
    aoi_threshold: float = Field(default=0.42, ge=0.05, le=0.95)
    aoi_merge_distance_m: float = Field(default=7.5, ge=0.0, le=30.0)
    max_aois_per_field: int = Field(default=12, ge=1, le=50)
    recall_target: float = Field(default=0.75, ge=0.1, le=1.0)
    drone: DroneParams = Field(default_factory=DroneParams)
    treatment: TreatmentParams = Field(default_factory=TreatmentParams)
    include_simulated_closeup_classifier: bool = Field(default=True)
    simulated_classifier_disease_sensitivity: float = Field(default=0.88, ge=0.1, le=1.0)
    simulated_classifier_healthy_specificity: float = Field(default=0.85, ge=0.1, le=1.0)
    notes: str = Field(
        default="Synthetic simulation — estimated, not field-validated. Commercial drone and F450 prototype assumptions are separated."
    )


def apply_preset(cfg: SimulationConfig) -> SimulationConfig:
    """Apply preset or prototype drone defaults cleanly."""
    data = cfg.model_dump()
    if cfg.drone.profile == DroneProfile.PROTOTYPE_F450 and cfg.drone.battery_capacity_mah == 16000.0:
        data["drone"].update({
            "battery_voltage_v": 11.1,
            "battery_capacity_mah": 2200.0,
            "airframe_mass_kg": 1.4,
            "battery_mass_kg": 0.2,
            "ref_total_mass_kg": 1.6,
            "base_cruise_power_w": 180.0,
            "base_hover_power_w": 210.0,
            "cruise_speed_mps": 6.0,
            "scan_speed_mps": 5.0,
            "takeoff_landing_wh": 1.2,
            "spray_tank_capacity_l": 1.0,
        })
    if cfg.preset == SimulationPreset.HIGH_DISEASE_PRESSURE:
        data["aoi_threshold"] = 0.35
    elif cfg.preset == SimulationPreset.SMALLHOLDER_CONSERVATIVE:
        data["field_size_min_ha"] = 0.20
        data["field_size_max_ha"] = 1.20
        data["aoi_threshold"] = 0.45
    elif cfg.preset == SimulationPreset.LOW_QUALITY_STRESS:
        data["aoi_threshold"] = 0.40
    return SimulationConfig(**data)
