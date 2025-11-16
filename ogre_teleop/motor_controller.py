#!/usr/bin/env python3
"""
Motor Controller for Mecanum Drive Robot

Handles PCA9685 PWM control and mecanum drive kinematics.
Motor positions: M1=FR, M2=RR, M3=RL, M4=FL
"""

import board
import busio
from adafruit_pca9685 import PCA9685


class MotorController:
    """
    Mecanum drive motor controller using PCA9685 and BTS7960 H-bridges.

    Motor Layout:
        M4 (FL)  ----  M1 (FR)
           |            |
           |            |
        M3 (RL)  ----  M2 (RR)

    Wheel Configuration (X-pattern):
        M4 (FL): / rollers
        M1 (FR): \ rollers
        M3 (RL): \ rollers
        M2 (RR): / rollers
    """

    def __init__(self, i2c_address=0x40, pwm_frequency=1000, max_speed=1.0):
        """
        Initialize motor controller.

        Args:
            i2c_address: PCA9685 I2C address (default 0x40)
            pwm_frequency: PWM frequency in Hz (default 1000)
            max_speed: Maximum motor speed 0.0-1.0 (default 1.0)
        """
        self.i2c_address = i2c_address
        self.pwm_frequency = pwm_frequency
        self.max_speed = max_speed

        # Motor channel mapping: motor_id -> (RPWM_channel, LPWM_channel)
        # M1 and M2 have swapped channels due to wiring
        self.motor_channels = {
            1: (1, 0),  # M1 (FR): CH1→RPWM, CH0→LPWM (swapped)
            2: (3, 2),  # M2 (RR): CH3→RPWM, CH2→LPWM (swapped)
            3: (4, 5),  # M3 (RL): CH4→RPWM, CH5→LPWM
            4: (6, 7),  # M4 (FL): CH6→RPWM, CH7→LPWM
        }

        # Initialize I2C and PCA9685
        print(f"[MotorController] Initializing I²C Bus 7...")
        self.i2c = busio.I2C(board.SCL, board.SDA)

        print(f"[MotorController] Connecting to PCA9685 at 0x{i2c_address:02X}...")
        self.pca = PCA9685(self.i2c, address=i2c_address)
        self.pca.frequency = pwm_frequency

        # Initialize all motors off
        self._all_channels_off()
        print(f"[MotorController] Initialized @ {pwm_frequency} Hz, max_speed={max_speed}")

    def _duty_cycle_to_u16(self, duty: float) -> int:
        """Convert duty cycle (0.0-1.0) to 16-bit PWM value."""
        duty = max(0.0, min(1.0, duty))
        return int(duty * 0xFFFF)

    def _set_motor_raw(self, motor_id: int, rpwm_duty: float, lpwm_duty: float):
        """
        Set raw PWM duty cycles for a motor.

        Args:
            motor_id: Motor number (1-4)
            rpwm_duty: Right PWM duty cycle 0.0-1.0 (forward)
            lpwm_duty: Left PWM duty cycle 0.0-1.0 (reverse)
        """
        if motor_id not in self.motor_channels:
            raise ValueError(f"Invalid motor_id: {motor_id}. Must be 1-4.")

        rpwm_ch, lpwm_ch = self.motor_channels[motor_id]
        self.pca.channels[rpwm_ch].duty_cycle = self._duty_cycle_to_u16(rpwm_duty)
        self.pca.channels[lpwm_ch].duty_cycle = self._duty_cycle_to_u16(lpwm_duty)

    def _set_motor_speed(self, motor_id: int, speed: float):
        """
        Set motor speed and direction.

        Args:
            motor_id: Motor number (1-4)
            speed: Motor speed -1.0 to 1.0 (negative=reverse, positive=forward)
        """
        # Clamp speed
        speed = max(-1.0, min(1.0, speed))

        # Apply max_speed limit
        speed = speed * self.max_speed

        # Convert to RPWM/LPWM
        if speed >= 0:
            # Forward: RPWM active, LPWM off
            self._set_motor_raw(motor_id, abs(speed), 0.0)
        else:
            # Reverse: LPWM active, RPWM off
            self._set_motor_raw(motor_id, 0.0, abs(speed))

    def set_velocity(self, vx: float, vy: float, vtheta: float):
        """
        Set mecanum drive velocity.

        Args:
            vx: Forward/backward velocity -1.0 to 1.0 (positive=forward)
            vy: Left/right strafe velocity -1.0 to 1.0 (positive=left)
            vtheta: Rotational velocity -1.0 to 1.0 (positive=CCW)
        """
        # Mecanum kinematics (X-configuration)
        # Motor layout and wheel angles:
        #   M4 (FL, /) --- M1 (FR, \)
        #   M3 (RL, \) --- M2 (RR, /)

        # Mecanum kinematics (X-configuration) - Y inverted for correct strafe direction
        fl_speed = vx - vy - vtheta  # M4 (FL)
        fr_speed = vx + vy + vtheta  # M1 (FR)
        rl_speed = vx + vy - vtheta  # M3 (RL)
        rr_speed = vx - vy + vtheta  # M2 (RR)

        # Normalize speeds to keep all values within [-1, 1]
        speeds = [fl_speed, fr_speed, rl_speed, rr_speed]
        max_magnitude = max(abs(s) for s in speeds)

        if max_magnitude > 1.0:
            # Scale all speeds proportionally
            scale = 1.0 / max_magnitude
            fl_speed *= scale
            fr_speed *= scale
            rl_speed *= scale
            rr_speed *= scale

        # Apply to motors
        self._set_motor_speed(4, fl_speed)  # M4 = Front-left
        self._set_motor_speed(1, fr_speed)  # M1 = Front-right
        self._set_motor_speed(3, rl_speed)  # M3 = Rear-left
        self._set_motor_speed(2, rr_speed)  # M2 = Rear-right

    def stop(self):
        """Stop all motors immediately."""
        self._all_channels_off()

    def _all_channels_off(self):
        """Set all 16 PWM channels to 0% duty cycle."""
        for ch in range(16):
            self.pca.channels[ch].duty_cycle = 0

    def cleanup(self):
        """Clean up resources and stop motors."""
        self._all_channels_off()
        if self.pca is not None:
            self.pca.deinit()
        print("[MotorController] Cleanup complete")

    def __del__(self):
        """Destructor ensures cleanup."""
        try:
            self.cleanup()
        except:
            pass
