# Simple Garden Watering System

``` My Hunter garden watering system was damaged. Instead of replacing it, I thought I would take on the challenge of building one myself. How hard could it be???

Well here is the fruits of my labour. I did have help from GitHub Co-Pilot, which made the job easier.

No guarantees given!
```

**Autonomous Raspberry Pi Pico garden watering controller with 4 stations, RTC scheduling, logging, and safety features.**

## Features

- ✅ **4 Independent Stations** - Individual scheduling and timing
- ✅ **RTC Timekeeping** - DS3231 with battery backup for accurate timing
- ✅ **Smart Scheduling** - Day of week + time-based watering schedules  
- ✅ **Safety Systems** - Watchdog timer, emergency stops, maximum runtime limits
- ✅ **Data Logging** - File logging with automatic rotation and disk space management
- ✅ **Debug Mode** - Comprehensive debugging for development and troubleshooting
- ✅ **Production Ready** - Clean, minimal output and professional error handling
- ✅ **24V Power System** - Single 24V supply powers both valves and controller
- ✅ **Auto Recovery** - Restarts automatically after power cuts

## Quick Start

### 1. Hardware Setup
See [WIRING.md](WIRING.md) for complete wiring instructions.

### 2. Software Setup
1. Upload `main.py` to your Pico using Thonny
2. Set the current time (in manual mode):
   - Ensure `MANUAL_MODE = True` is uncommented in `main.py`
   - Run `main.py` and use these commands in Thonny:
```python
set_time(2025, 10, 6, 14, 30, 0)  # Year, Month, Day, Hour, Minute, Second
show_time()  # Verify time is correct
```

3. Configure your watering schedule in `main.py`:
```python
# Station 1: FLOWER BED - Tuesday, Thursday, Sunday at 9:00 AM for 15 minutes  
STATION_1 = {'enabled': True, 'days': [1, 3, 6], 'hour': 9, 'minute': 0, 'duration': 15}
```

4. Enable auto-start by commenting out the MANUAL_MODE line:
```python
# MANUAL_MODE = True  # Comment this out for auto-start
```

5. Run the system - it will start automatically on power-up!

## Configuration Options

### Station Scheduling
Edit these variables in `main.py`:

```python
STATION_1 = {'enabled': True, 'days': [1, 3, 6], 'hour': 9, 'minute': 0, 'duration': 15}
STATION_2 = {'enabled': True, 'days': [1, 3], 'hour': 9, 'minute': 15, 'duration': 20}  
STATION_3 = {'enabled': True, 'days': [0, 2, 4], 'hour': 6, 'minute': 0, 'duration': 30}
STATION_4 = {'enabled': False, 'days': [], 'hour': 0, 'minute': 0, 'duration': 0}
```

**Day Numbers:**
- 0=Monday, 1=Tuesday, 2=Wednesday, 3=Thursday, 4=Friday, 5=Saturday, 6=Sunday

### System Settings
```python
LOG_TO_FILE = True          # Enable/disable file logging
DEBUG_MODE = False          # Enable for troubleshooting
MAX_WATERING_TIME = 60      # Safety limit (minutes)
WATCHDOG_TIMEOUT = 8        # System restart timeout (seconds)
```

## Components Needed

### Essential Components
- 1x Raspberry Pi Pico
- 1x 4-Channel Relay Module (5V)  
- 1x Real Time Clock Module (DS3231 with battery backup)
- 4x Solenoid Valves (24V) - for your pressure-fed system
- 1x 24V Power Supply (for valves and system power)

**Voltage Regulator (choose one):**
- **Option A**: LM7805 Linear Regulator + 100µF & 10µF capacitors + heat sink
- **Option B**: 24V→5V Buck Converter Module (recommended)

### Optional Components  
- Waterproof project box
- Fuses for valve protection
- Wire nuts/connectors
- Additional filtering capacitors (0.1µF ceramic)

## Power Supply & Voltage Regulation

### Option A: LM7805 Linear Regulator (Budget Option)

**Circuit:**
```
24V Input → [100µF Cap] → LM7805 → [10µF Cap] → 5V Output
            (+)    (-)     IN OUT     (+)  (-)
                           |  |
                           |  GND
                           |
                       [Heat Sink]
```

**LM7805 Pinout (TO-220 package):**
- Pin 1: INPUT (24V+)
- Pin 2: GROUND 
- Pin 3: OUTPUT (5V)


### Option B: Buck Converter Module (Recommended)

**Examples:**
- LM2596 Module
- MP1584EN Module  
- Generic 24V→5V Buck Converter

**Circuit:**
```
24V Input → Buck Converter Module → 5V Output
                   (adjust pot)
```

### Power Connections (Both Options)
```
24V Power Supply:
24V+ → Voltage Regulator Input + All relay COM terminals
24V- → GND (common ground for entire system)

Regulator Output:
5V → Relay Module VCC + Pico VBUS
GND → All ground connections
```

### Raspberry Pi Pico to Relay Module
```
Pico Pin    →  Relay Module
GP13        →  Station 1 (IN1)
GP12        →  Station 2 (IN2) 
GP11        →  Station 3 (IN3)
GP10        →  Station 4 (IN4)
VBUS (5V)   →  VCC (from voltage regulator output)
GND         →  GND (common ground)
```

### Real Time Clock (DS3231) Connections  
```
RTC Pin     →  Pico Pin
VCC         →  3.3V (Pico provides this)
GND         →  GND (common ground)
SDA         →  GP4 
SCL         →  GP5 
```

### 24V Solenoid Valves (Pressure Fed System)
```
Each Station:
24V+ → Relay COM terminal (from 24V supply)
Relay NO → Solenoid valve (+) 
Solenoid valve (-) → 24V Ground (common ground)
```


### Power Supply
```
24V Supply:
(+) → All relay COM terminals  
(-) → All solenoid valve negatives
```

## Complete Wiring Diagram

```
24V Power Supply
┌─────────────┐
│    24V+     │──┬──[100µF]──┐
│             │  │           │
│    24V-     │──┼───────────┼─────────────────── GND (Common)
└─────────────┘  │           │
                 │      ┌────▼────┐
                 │      │ LM7805  │
                 │      │ IN  OUT │── 5V ──[10µF]── 5V Rail
                 │      │   GND   │
                 │      └────┬────┘
                 │           │
                 │           GND
                 │
            ┌────▼──── 24V Rail (to relay COM terminals)
            │
    ┌───────▼───────┐          RTC DS3231
    │ Raspberry Pi  │          ┌─────────┐
    │ Pico          │          │ VCC(3.3V) SDA │
    │   3.3V  VBUS  │──5V──────│ GND     SCL │
    │   GND   GND   │──GND─────│         │
    │   GP4         │──────────│ GP4     │
    │   GP5         │──────────│ GP5     │
    │   GP13        │──┐       └─────────┘
    │   GP12        │──┤
    │   GP11        │──┤       4-Channel Relay Module
    │   GP10        │──┤       ┌─────────────────────┐
    └───────────────┘  └───────│ IN1 IN2 IN3 IN4 VCC(5V) GND │
                               │ COM NO  COM NO  COM NO  COM NO │
                               └──┬─┬───┬─┬───┬─┬───┬─┬─┘
                                  │ │   │ │   │ │   │ │
                              24V+│ │   │ │   │ │   │ │
                                  │ │   │ │   │ │   │ │
                               ┌──┘ │   │ │   │ │   │ │
                               │ ┌──┘   │ │   │ │   │ │  
                               │ │ ┌────┘ │   │ │   │ │
                               │ │ │ ┌────┘   │ │   │ │
                               │ │ │ │ ┌──────┘ │   │ │
                               │ │ │ │ │ ┌──────┘   │ │
                               │ │ │ │ │ │ ┌────────┘ │
                               │ │ │ │ │ │ │ ┌────────┘
                               ▼ ▼ ▼ ▼ ▼ ▼ ▼ ▼
                      24V Valve1 Valve2 Valve3 Valve4
                               │   │     │     │
                               └───┴─────┴─────┴──── GND
```

## Safety Wiring Notes

### Electrical Safety
1. **Fuse Protection**: Add 1A fuses between power supply and each solenoid valve
2. **Isolation**: Use relay module with optocoupler isolation
3. **Grounding**: Ensure all grounds are properly connected
4. **Wire Gauge**: Use appropriate wire gauge for current (typically 18-22 AWG for control signals, 14-16 AWG for power)

### Water Protection  
1. **Waterproof Enclosure**: Use IP65 rated box for electronics
2. **Cable Glands**: Proper sealed entry points for wires
3. **Elevated Mounting**: Keep electronics above potential flood level
4. **Drainage**: Ensure any moisture can drain away

### Relay Selection
- **Voltage Rating**: Minimum 24V DC rating for 12V loads
- **Current Rating**: Minimum 2A per channel for typical solenoid valves
- **Contact Type**: Use NO (Normally Open) contacts for safety
- **Isolation**: Optocoupler isolation recommended

## Quick Setup Steps

### 1. Upload Code
- Copy `main.py` to your Pico using Thonny

### 2. Set Time (in manual mode)
- Ensure `MANUAL_MODE = True` is enabled in `main.py`
- Run `main.py` and execute these commands:
```python
set_time(2025, 10, 6, 14, 30, 0)  # Current date/time
show_time()  # Verify time is set
```

## Usage Instructions

### Manual Control Functions
When `MANUAL_MODE = True`, use these functions in Thonny:

```python
# Time management
set_time(2025, 10, 6, 14, 30, 0)    # Set current date/time
show_time()                          # Display current time

# Relay testing (before connecting water)
test_relay(1)                        # Test individual station (1-4)
test_all_relays()                    # Test all stations in sequence

# System control  
system = SimpleWateringSystem()      # Create system instance
system.run()                         # Start the watering system

# Maintenance
check_disk_space()                   # Check available storage
clean_logs()                         # Manually clean log files
```

### Testing Relays (Before Connecting Water)
Use these functions in manual mode to test relay operation:

```python
# Test a single station (1-4)
test_relay(1)              # Test Station 1 (GP13)
test_relay(2)              # Test Station 2 (GP12)

# Test all stations at once
test_all_relays()          # Tests all 4 stations in sequence
```

**What to expect:**
- You should hear relay clicks for each test
- LED indicators on relay module should light up
- Each test runs relay ON for 2 seconds, then OFF

### Debug Mode
Enable debugging by setting `DEBUG_MODE = True` in main.py for detailed output:
- Station scheduling decisions
- Relay on/off operations  
- Time and schedule matching
- System status information

### Production Mode (Default)
With `DEBUG_MODE = False`:
- Clean, minimal console output
- Professional logging format
- Error messages only when needed
- Optimized for unattended operation

## Important Safety Notes

### Voltage Regulator Selection

**For LM7805 Linear Regulator:**
- **Heat Sink Required**: Will get very hot (19V × current = heat)
- **Ventilation**: Ensure good airflow around regulator
- **Current Limit**: LM7805 max 1A output (sufficient for Pico + relays)
- **Power Loss**: 19V × 0.2A = 3.8W wasted as heat

**For Buck Converter Module:**
- **Adjustment**: Set output to exactly 5.0V using onboard potentiometer
- **Current Rating**: Ensure module rated for at least 500mA
- **Input Range**: Verify module accepts 24V input (some are 12V max)
- **Mounting**: Secure module to prevent vibration damage

### Power Calculations
```
Linear Regulator (LM7805):
24V → 5V = 19V dropped × 0.2A = 3.8W heat (25% efficient)

Buck Converter:
24V → 5V at 90% efficiency = 0.2W heat (90% efficient)
```

## System Operation

### Automatic Startup
When `MANUAL_MODE` is commented out:
- System starts automatically on power-up
- Loads schedules and initializes hardware  
- Begins monitoring for scheduled watering times
- LED blinks to indicate system is alive

### Safety Features
- **Watchdog Timer**: Resets system if it freezes (8-second timeout)
- **Maximum Runtime**: Stations cannot exceed `MAX_WATERING_TIME` 
- **Emergency Stop**: `Ctrl+C` or errors trigger immediate shutdown
- **Disk Space Monitoring**: Prevents storage overflow
- **Log Rotation**: Automatic cleanup when logs get too large

### Logging System
- **Event Logging**: All watering events, errors, and system status
- **File Storage**: `watering.log` with automatic rotation at 100KB
- **Heartbeat**: System alive confirmation every 10 minutes
- **Debug Logs**: Detailed troubleshooting info when `DEBUG_MODE = True`

## Troubleshooting

### Software Issues
**System doesn't start automatically**:
- Check that `MANUAL_MODE = True` is commented out in main.py  
- Verify RTC time is set correctly with `show_time()`
- Enable `DEBUG_MODE = True` for detailed startup info

**Stations don't water at scheduled times**:
- Verify current time with `show_time()`
- Check schedule configuration (day numbers, time format)
- Enable `DEBUG_MODE = True` to see scheduling decisions
- Ensure station is `enabled: True` in schedule

**Stations don't turn off**:
- Check that RTC time is advancing properly
- Verify power supply stability (watchdog may be resetting system)
- Check log file for error messages

**System resets frequently**:
- Check 5V power supply stability
- Verify all ground connections are secure
- May indicate hardware issue with relay module

### Hardware Issues
**No relay clicks**: 
- Check 5V output from voltage regulator (should be 4.8-5.2V)
- Verify VBUS (5V) connection to relay module VCC
- For LM7805: Check hasn't overheated (add heat sink if hot)
- For Buck Converter: Adjust output voltage potentiometer

**Wrong time after power cut**: 
- Check DS3231 RTC battery (CR2032)
- Verify RTC module connections (GP4/GP5 for I2C)
- Re-run `set_time()` to reset clock

**Valves don't operate**: 
- Check 24V power supply output
- Verify relay COM terminals have 24V
- Test valve directly with 24V supply
- Check relay NO (normally open) wiring to valve positive

**Power supply issues**:
- **LM7805 too hot**: Add larger heat sink, check for short circuits
- **Buck converter no output**: Verify input voltage, check wiring
- **Voltage drops under load**: Use higher current rated supply

### Maintenance
**Low disk space warnings**:
- Run `clean_logs()` to manually rotate logs
- Check `check_disk_space()` for current usage
- System automatically rotates logs at 100KB

**Performance optimization**:
- Keep log files under 50KB for best performance
- Use `DEBUG_MODE = False` in production for efficiency  
- Restart system monthly for optimal operation

## File Structure
```
garden_watering/
├── main.py          # Main system code
├── README.md        # This documentation  
├── WIRING.md        # Hardware wiring guide
└── watering.log     # System log file (auto-created)
```

## Version Information
- **Hardware**: Raspberry Pi Pico with MicroPython
- **Dependencies**: machine, time, uos (built-in MicroPython modules)
- **Pin Configuration**: GP13-GP10 (relays), GP4-GP5 (I2C RTC)
- **Power**: 24V input with 5V regulation for controller

