"""
Weather Simulation Module

Simulates weather conditions that affect structural health readings.
Rain events can temporarily increase degradation readings due to
moisture ingress and other environmental factors.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class WeatherState:
    """Current weather state for the simulation."""
    is_raining: bool = False
    rain_intensity: float = 0.0  # 0.0 to 1.0
    rain_started_at: Optional[datetime] = None
    rain_duration_readings: int = 0
    readings_since_rain: int = 0
    rain_effect_remaining: int = 0  # Readings with lingering rain effect


@dataclass
class WeatherConfig:
    """Configuration for weather simulation."""
    enabled: bool = True
    rain_probability: float = 0.15  # Probability of rain starting per hour
    rain_degradation_factor: float = 1.15  # Multiplier for degradation during/after rain
    rain_effect_duration: int = 4  # Number of readings with lingering effect
    min_rain_duration: int = 2  # Minimum readings during rain
    max_rain_duration: int = 8  # Maximum readings during rain


class WeatherSimulator:
    """
    Simulates weather patterns that affect sensor readings.

    Weather effects on structural health readings:
    - Rain increases apparent degradation due to moisture
    - Effect lingers for several readings after rain stops
    - Different intensities have different impacts
    """

    def __init__(self, config: Optional[WeatherConfig] = None):
        """
        Initialize weather simulator.

        Args:
            config: Weather configuration settings
        """
        self.config = config or WeatherConfig()
        self.state = WeatherState()
        self._last_update: Optional[datetime] = None

    def update(self, current_time: Optional[datetime] = None) -> None:
        """
        Update weather state based on time progression.

        Args:
            current_time: Current simulation time (defaults to now)
        """
        if not self.config.enabled:
            return

        current_time = current_time or datetime.utcnow()

        if self.state.is_raining:
            self._update_during_rain(current_time)
        else:
            self._check_for_new_rain(current_time)

        # Update lingering effects
        if self.state.rain_effect_remaining > 0 and not self.state.is_raining:
            self.state.rain_effect_remaining -= 1

        self._last_update = current_time

    def _update_during_rain(self, current_time: datetime) -> None:
        """Handle state updates while it's raining."""
        self.state.rain_duration_readings += 1

        # Check if rain should stop
        if self.state.rain_duration_readings >= self.config.max_rain_duration:
            self._stop_rain(current_time)
        elif (self.state.rain_duration_readings >= self.config.min_rain_duration
              and random.random() < 0.3):  # 30% chance to stop each reading
            self._stop_rain(current_time)

    def _check_for_new_rain(self, current_time: datetime) -> None:
        """Check if rain should start."""
        # Convert probability to per-reading basis (assuming ~4 readings per hour)
        per_reading_probability = self.config.rain_probability / 4

        if random.random() < per_reading_probability:
            self._start_rain(current_time)

    def _start_rain(self, current_time: datetime) -> None:
        """Start a rain event."""
        self.state.is_raining = True
        self.state.rain_intensity = random.uniform(0.3, 1.0)
        self.state.rain_started_at = current_time
        self.state.rain_duration_readings = 0
        self.state.readings_since_rain = 0
        logger.info(f"Rain started at {current_time} with intensity {self.state.rain_intensity:.2f}")

    def _stop_rain(self, current_time: datetime) -> None:
        """Stop the current rain event."""
        self.state.is_raining = False
        self.state.rain_intensity = 0.0
        self.state.rain_effect_remaining = self.config.rain_effect_duration
        logger.info(f"Rain stopped at {current_time} after {self.state.rain_duration_readings} readings")

    def get_degradation_factor(self) -> float:
        """
        Get the current weather-based degradation factor.

        Returns:
            Multiplier for degradation readings (1.0 = no effect)
        """
        if not self.config.enabled:
            return 1.0

        if self.state.is_raining:
            # Scale factor by rain intensity
            base_factor = self.config.rain_degradation_factor
            intensity_bonus = (base_factor - 1.0) * self.state.rain_intensity
            return 1.0 + intensity_bonus

        if self.state.rain_effect_remaining > 0:
            # Lingering effect decays over time
            decay = self.state.rain_effect_remaining / self.config.rain_effect_duration
            effect = (self.config.rain_degradation_factor - 1.0) * decay * 0.5
            return 1.0 + effect

        return 1.0

    def is_raining(self) -> bool:
        """Check if it's currently raining."""
        return self.state.is_raining

    def get_rain_intensity(self) -> float:
        """Get current rain intensity (0.0 to 1.0)."""
        return self.state.rain_intensity if self.state.is_raining else 0.0

    def has_recent_rain(self) -> bool:
        """Check if there's been recent rain affecting readings."""
        return self.state.is_raining or self.state.rain_effect_remaining > 0

    def get_weather_description(self) -> str:
        """Get human-readable weather description."""
        if self.state.is_raining:
            if self.state.rain_intensity > 0.7:
                return "Heavy Rain"
            elif self.state.rain_intensity > 0.4:
                return "Moderate Rain"
            else:
                return "Light Rain"
        elif self.state.rain_effect_remaining > 0:
            return "Post-Rain (Wet)"
        else:
            return "Clear"

    def reset(self) -> None:
        """Reset weather state to defaults."""
        self.state = WeatherState()
        self._last_update = None
