################################################################################
#
# Simple Garden Watering Timer for the Raspberry Pi Pico (No WiFi)
#
# By James Cumming - https://github.com/jamescumming/pico-garden-watering
#
################################################################################

# Change Log:
# 2024-06-10 v1.0 Initial release


"""
Simple Garden Watering Timer for Raspberry Pi Pico
- 4 stations with relays on GP13, GP12, GP11, GP10  
- Edit YOUR_SCHEDULE below to set when to water
- Includes logging and watchdog safety features
"""

from machine import Pin, RTC, WDT, I2C
import time

# ====================================
# YOUR SCHEDULE - EDIT THESE LINES:
# ====================================

# Station 1: FLOWER BED - Tuesday, Thursday, Sunday at 9:00 AM for 10 minutes
STATION_1 = {'enabled': True, 'days': [1, 3, 6], 'hour': 9, 'minute': 0, 'duration': 10}

# Station 2: TREES - Tuesday, Thursday at 9:15 AM for 10 minutes
STATION_2 = {'enabled': True, 'days': [1, 3], 'hour': 9, 'minute': 15, 'duration': 10}

# Station 3: LAWN - Monday, Wednesday, Friday at 9:30 AM for 10 minutes
STATION_3 = {'enabled': True, 'days': [0, 2, 4], 'hour': 9, 'minute': 30, 'duration': 10}

# Station 4: Disabled
STATION_4 = {'enabled': False, 'days': [], 'hour': 0, 'minute': 0, 'duration': 0}

# Days: 0=Monday, 1=Tuesday, 2=Wednesday, 3=Thursday, 4=Friday, 5=Saturday, 6=Sunday


# ====================================
# LOGGING & SAFETY CONFIG:
# ====================================

LOG_TO_FILE = True          # True = log to file and screen, False = screen only
LOG_FILE = "watering.log"   # Log file name
MAX_LOG_SIZE = 100000       # Max log file size in bytes (~100KB, keeps 2-3 months of logs)
LOG_BACKUP_LINES = 100      # Keep last 100 lines when rotating log
WATCHDOG_TIMEOUT = 8        # Watchdog timeout in seconds (8s is max on Pico)
MAX_WATERING_TIME = 60      # Maximum minutes any station can run (safety limit)
DEBUG_MODE = False          # True = show debug info, False = production mode


# ====================================
# SYSTEM CODE - DON'T CHANGE BELOW
# ====================================

class DS3231:
    """DS3231 Real Time Clock driver for I2C"""
    
    def __init__(self, i2c, address=0x68):
        self.i2c = i2c
        self.address = address
        
    def _bcd_to_int(self, bcd):
        """Convert BCD to integer"""
        return (bcd >> 4) * 10 + (bcd & 0x0F)
    
    def _int_to_bcd(self, value):
        """Convert integer to BCD"""
        return ((value // 10) << 4) | (value % 10)
    
    def datetime(self, datetime_tuple=None):
        """Get or set the date and time"""
        if datetime_tuple is None:
            # Read time from DS3231
            try:
                data = self.i2c.readfrom_mem(self.address, 0x00, 7)
                second = self._bcd_to_int(data[0] & 0x7F)
                minute = self._bcd_to_int(data[1] & 0x7F)
                hour = self._bcd_to_int(data[2] & 0x3F)
                weekday = self._bcd_to_int(data[3] & 0x07) - 1  # DS3231 uses 1-7, we use 0-6
                day = self._bcd_to_int(data[4] & 0x3F)
                month = self._bcd_to_int(data[5] & 0x1F)
                year = self._bcd_to_int(data[6]) + 2000
                
                return (year, month, day, weekday, hour, minute, second, 0)
            except Exception as e:
                # If DS3231 fails, return a default time and log error
                if DEBUG_MODE:
                    print(f"DS3231 read error: {e}")
                return (2025, 1, 1, 0, 0, 0, 0, 0)  # Default to 2025-01-01
        else:
            # Set time on DS3231
            try:
                year, month, day, weekday, hour, minute, second, _ = datetime_tuple
                data = bytearray([
                    self._int_to_bcd(second),
                    self._int_to_bcd(minute),
                    self._int_to_bcd(hour),
                    self._int_to_bcd(weekday + 1),  # DS3231 uses 1-7, we use 0-6
                    self._int_to_bcd(day),
                    self._int_to_bcd(month),
                    self._int_to_bcd(year - 2000)
                ])
                self.i2c.writeto_mem(self.address, 0x00, data)
                return True
            except Exception as e:
                if DEBUG_MODE:
                    print(f"DS3231 write error: {e}")
                return False

class SimpleWateringSystem:
    def __init__(self):
        # Initialize hardware
        self.led = Pin("LED", Pin.OUT)
        
        # Initialize I2C for DS3231 RTC (GP4=SDA, GP5=SCL)
        try:
            self.i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)
            self.rtc = DS3231(self.i2c)
            
            # Test DS3231 communication
            test_time = self.rtc.datetime()
            if test_time[0] < 2020:  # Year is too old, DS3231 may need setup
                self.log("WARNING", "DS3231 RTC may need time setup - check battery and run set_time() in Manual Mode")
            else:
                self.log("SYSTEM", f"DS3231 RTC initialized - current time: {test_time[0]}-{test_time[1]:02d}-{test_time[2]:02d} {test_time[4]:02d}:{test_time[5]:02d}:{test_time[6]:02d}")
                
        except Exception as e:
            self.log("ERROR", f"DS3231 RTC initialization failed: {e}")
            self.log("WARNING", "Falling back to internal RTC - time may reset on power loss!")
            self.rtc = RTC()  # Fall back to internal RTC
        
        # Initialize watchdog timer (resets system if it freezes)
        try:
            self.wdt = WDT(timeout=WATCHDOG_TIMEOUT * 1000)  # Convert to milliseconds
            self.log("SYSTEM", f"Watchdog initialized - {WATCHDOG_TIMEOUT}s timeout")
        except:
            self.wdt = None
            self.log("WARNING", "Watchdog not available on this board")
        
        # Initialize relays (all off)
        self.relays = {
            1: Pin(13, Pin.OUT),  # Station 1 -> GP13
            2: Pin(12, Pin.OUT),  # Station 2 -> GP12
            3: Pin(11, Pin.OUT),  # Station 3 -> GP11
            4: Pin(10, Pin.OUT)   # Station 4 -> GP10
        }
        
        # Turn all relays off at startup
        for relay in self.relays.values():
            relay.off()
        
        # Load schedules
        self.schedules = {
            1: STATION_1,
            2: STATION_2,
            3: STATION_3,
            4: STATION_4
        }
        
        # Track watering state
        self.watering_until = {1: 0, 2: 0, 3: 0, 4: 0}
        self.watering_started = {1: 0, 2: 0, 3: 0, 4: 0}  # Track when watering started
        
        # Check disk space and log status
        free_space = self.get_disk_space()
        if free_space:
            free_kb = free_space // 1024
            self.log("SYSTEM", f"Free disk space: {free_kb} KB")
            if free_space < 50000:  # Less than 50KB
                self.log("WARNING", f"Low disk space - consider cleaning files")
        
        # Check log file size at startup
        self.check_log_size()
        
        # Log system startup
        self.log("SYSTEM", "Garden Watering System Started")
        self.log("SYSTEM", "Stations: 4 (GP13, GP12, GP11, GP10)")
        self.log("SYSTEM", f"Logging: {'file + screen' if LOG_TO_FILE else 'screen only'}")
        self.log("SYSTEM", f"Log file: {LOG_FILE} (max {MAX_LOG_SIZE//1000}KB)")
        self.log("SYSTEM", f"Safety limit: {MAX_WATERING_TIME} min max per station")
        self.print_schedules()
    
    def check_log_size(self):
        """Check if log file is too large and rotate it if needed"""
        if not LOG_TO_FILE:
            return
            
        try:
            # Check if log file exists and get its size
            import uos
            try:
                file_size = uos.stat(LOG_FILE)[6]  # Get file size
            except OSError:
                return  # File doesn't exist yet
            
            if file_size > MAX_LOG_SIZE:
                self.rotate_log()
                
        except Exception as e:
            if DEBUG_MODE:
                print(f"Error checking log size: {e}")
    
    def rotate_log(self):
        """Rotate log file when it gets too large"""
        try:
            # Read the last N lines to keep
            lines_to_keep = []
            
            with open(LOG_FILE, "r") as f:
                all_lines = f.readlines()
                lines_to_keep = all_lines[-LOG_BACKUP_LINES:] if len(all_lines) > LOG_BACKUP_LINES else all_lines
            
            # Rewrite file with just the recent lines
            with open(LOG_FILE, "w") as f:
                f.writelines(lines_to_keep)
            
            # Add rotation notice
            current_time = self.rtc.datetime()
            year, month, day, weekday, hour, minute, second, _ = current_time
            timestamp = f"{year}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"
            
            with open(LOG_FILE, "a") as f:
                f.write(f"[{timestamp}] SYSTEM: Log rotated - kept last {len(lines_to_keep)} entries\n")
            
            if DEBUG_MODE:
                print(f"[{timestamp}] SYSTEM: Log file rotated - kept {len(lines_to_keep)} recent entries")
            
        except Exception as e:
            if DEBUG_MODE:
                print(f"Error rotating log: {e}")
    
    def get_disk_space(self):
        """Get available disk space in bytes"""
        try:
            import uos
            statvfs = uos.statvfs('/')
            free_space = statvfs[0] * statvfs[3]  # block size * free blocks
            return free_space
        except Exception as e:
            if DEBUG_MODE:
                print(f"Error getting disk space: {e}")
            return None
    
    def debug_print(self, message):
        """Print debug messages only if DEBUG_MODE is enabled"""
        if DEBUG_MODE:
            print(f"DEBUG: {message}")
    
    def log(self, event_type, message):
        """Log events to file and/or screen with size management"""
        current_time = self.rtc.datetime()
        year, month, day, weekday, hour, minute, second, _ = current_time
        timestamp = f"{year}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"
        
        log_entry = f"[{timestamp}] {event_type}: {message}"
        
        # Always print to screen
        print(log_entry)
        
        # Optionally log to file
        if LOG_TO_FILE:
            try:
                # Check log size every 50 entries (to avoid checking too often)
                if not hasattr(self, '_log_counter'):
                    self._log_counter = 0
                
                self._log_counter += 1
                if self._log_counter % 50 == 0:
                    self.check_log_size()
                
                # Write to log file
                with open(LOG_FILE, "a") as f:
                    f.write(log_entry + "\n")
                    
            except Exception as e:
                print(f"[{timestamp}] ERROR: Could not write to log file: {e}")
                
                # If disk is full, try emergency cleanup
                try:
                    free_space = self.get_disk_space()
                    if free_space is not None and free_space < 10000:  # Less than 10KB free
                        print(f"[{timestamp}] WARNING: Low disk space ({free_space} bytes) - rotating log")
                        self.rotate_log()
                except:
                    pass
    
    def print_schedules(self):
        """Print current schedules"""
        days_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        
        for station_id, schedule in self.schedules.items():
            if schedule['enabled']:
                day_names = [days_names[d] for d in schedule['days']]
                self.log("CONFIG", f"Station {station_id}: {'/'.join(day_names)} at {schedule['hour']:02d}:{schedule['minute']:02d} for {schedule['duration']} min")
            else:
                self.log("CONFIG", f"Station {station_id}: Disabled")
    
    def should_start_watering(self, station_id, current_time):
        """Check if station should start watering"""
        schedule = self.schedules[station_id]
        
        if not schedule['enabled']:
            return False
        
        if self.watering_until[station_id] > 0:  # Already watering
            return False
        
        # Extract time components from tuple: (year, month, day, weekday, hour, minute, second, subsecond)
        year, month, day, weekday, hour, minute, second, subsecond = current_time
        
        self.debug_print(f"Station {station_id}: weekday={weekday}, hour={hour}, minute={minute}")
        self.debug_print(f"Schedule: enabled={schedule['enabled']}, days={schedule['days']}, time={schedule['hour']:02d}:{schedule['minute']:02d}")
        
        # Check day of week (0=Monday, 6=Sunday)
        if weekday not in schedule['days']:
            self.debug_print(f"Station {station_id}: Wrong day (weekday {weekday} not in {schedule['days']})")
            return False
        
        # Check time (exact match)
        if hour == schedule['hour'] and minute == schedule['minute']:
            self.debug_print(f"Station {station_id}: Time match! Starting watering.")
            return True
        else:
            return False
    
    def rtc_to_timestamp(self, rtc_time):
        """Convert RTC datetime tuple to timestamp"""
        # RTC format: (year, month, day, weekday, hour, minute, second, subsecond)
        # mktime format: (year, month, day, hour, minute, second, weekday, yearday, dst)
        year, month, day, weekday, hour, minute, second, subsecond = rtc_time
        
        # Calculate day of year (approximate - good enough for time differences)
        days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        if (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0):
            days_in_month[1] = 29  # leap year
        
        yearday = sum(days_in_month[:month-1]) + day
        
        # Create mktime-compatible tuple
        mktime_tuple = (year, month, day, hour, minute, second, weekday, yearday, -1)
        return time.mktime(mktime_tuple)
    
    def start_watering(self, station_id, current_time):
        """Start watering a station"""
        schedule = self.schedules[station_id]
        
        # Safety check - limit maximum watering time
        duration = min(schedule['duration'], MAX_WATERING_TIME)
        if duration != schedule['duration']:
            self.log("WARNING", f"Station {station_id} duration limited to {MAX_WATERING_TIME} min (was {schedule['duration']} min)")
        
        # Turn on relay
        self.relays[station_id].on()
        
        # Calculate end time
        current_timestamp = self.rtc_to_timestamp(current_time)
        end_timestamp = current_timestamp + (duration * 60)
        self.watering_until[station_id] = end_timestamp
        self.watering_started[station_id] = current_timestamp
        
        self.debug_print(f"Station {station_id} relay ON - will run until timestamp {end_timestamp}")
        
        # Log event
        self.log("WATERING", f"Station {station_id} started - duration {duration} minutes")
    
    def check_stop_watering(self, station_id, current_time):
        """Check if station should stop watering"""
        if self.watering_until[station_id] == 0:
            return False
        
        current_timestamp = self.rtc_to_timestamp(current_time)
        
        if current_timestamp >= self.watering_until[station_id]:
            # Calculate actual runtime
            runtime_seconds = current_timestamp - self.watering_started[station_id]
            runtime_minutes = runtime_seconds / 60
            
            # Turn off relay
            self.relays[station_id].off()
            self.watering_until[station_id] = 0
            self.watering_started[station_id] = 0
            
            self.debug_print(f"Station {station_id} relay OFF - ran for {runtime_minutes:.1f} minutes")
            
            self.log("WATERING", f"Station {station_id} finished - ran for {runtime_minutes:.1f} minutes")
            return True
        
        return False
    
    def emergency_stop_all(self, reason="Emergency stop"):
        """Emergency stop all stations - safety function"""
        stopped_any = False
        for station_id in range(1, 5):
            if self.watering_until[station_id] > 0:
                current_timestamp = self.rtc_to_timestamp(self.rtc.datetime())
                runtime_seconds = current_timestamp - self.watering_started[station_id]
                runtime_minutes = runtime_seconds / 60
                
                self.relays[station_id].off()
                self.watering_until[station_id] = 0
                self.watering_started[station_id] = 0
                
                self.log("EMERGENCY", f"Station {station_id} force stopped - {reason} - ran {runtime_minutes:.1f} min")
                stopped_any = True
        
        if stopped_any:
            self.log("EMERGENCY", f"All stations stopped - {reason}")
    
    def run(self):
        """Main watering loop with watchdog and safety monitoring"""
        self.log("SYSTEM", "Watering system main loop started")
        self.log("SYSTEM", "Press Ctrl+C to stop")
        
        loop_count = 0
        
        try:
            while True:
                current_time = self.rtc.datetime()
                current_timestamp = self.rtc_to_timestamp(current_time)
                loop_count += 1
                
                # Feed watchdog every loop (every second) to prevent system reset
                # This ensures it's fed well within the 8-second timeout
                if self.wdt:
                    self.wdt.feed()
                
                # Blink LED to show system is alive
                self.led.toggle()
                
                # Safety check - ensure no station has been running too long
                for station_id in range(1, 5):
                    if self.watering_until[station_id] > 0:  # Station is watering
                        runtime_seconds = current_timestamp - self.watering_started[station_id]
                        runtime_minutes = runtime_seconds / 60
                        
                        # Emergency stop if running longer than maximum allowed
                        if runtime_minutes > MAX_WATERING_TIME:
                            self.log("EMERGENCY", f"Station {station_id} exceeded max runtime ({runtime_minutes:.1f} min)")
                            self.relays[station_id].off()
                            self.watering_until[station_id] = 0
                            self.watering_started[station_id] = 0
                
                # Check each station for normal operation
                for station_id in range(1, 5):
                    # Check if should start watering
                    if self.should_start_watering(station_id, current_time):
                        self.start_watering(station_id, current_time)
                    
                    # Check if should stop watering
                    self.check_stop_watering(station_id, current_time)
                
                # Log heartbeat every 10 minutes (600 loops) and check disk space
                if loop_count % 600 == 0:
                    active_stations = sum(1 for i in range(1, 5) if self.watering_until[i] > 0)
                    
                    # Check disk space periodically
                    free_space = self.get_disk_space()
                    if free_space:
                        free_kb = free_space // 1024
                        self.log("HEARTBEAT", f"System alive - {active_stations} stations active - {free_kb}KB free")
                        
                        # Emergency cleanup if very low on space
                        if free_space < 20000:  # Less than 20KB
                            self.log("WARNING", "Critical disk space - forcing log rotation")
                            self.rotate_log()
                    else:
                        self.log("HEARTBEAT", f"System alive - {active_stations} stations active")
                
                time.sleep(1)  # Check every second
        
        except KeyboardInterrupt:
            self.log("SYSTEM", "Keyboard interrupt - stopping system")
            self.emergency_stop_all("User interrupt")
            
        except Exception as e:
            self.log("ERROR", f"Unexpected error: {e}")
            self.emergency_stop_all(f"System error: {e}")
            
        finally:
            # Ensure all relays are off
            for station_id in range(1, 5):
                self.relays[station_id].off()
                self.watering_until[station_id] = 0
                self.watering_started[station_id] = 0
            
            self.led.off()
            self.log("SYSTEM", "System stopped safely - all stations off")

# Helper functions for manual control
def set_time(year, month, day, hour, minute, second, weekday=None):
    """Set the DS3231 RTC time
    
    Args:
        year, month, day, hour, minute, second: Time components
        weekday: Optional weekday (0=Monday, 6=Sunday). If None, will be calculated.
    
    Example: set_time(2025, 10, 6, 14, 30, 0)  # October 6, 2025 2:30 PM
    """
    try:
        # If weekday not provided, calculate it using simple day-counting from known reference
        if weekday is None:
            # January 1, 2000 was a Saturday (weekday 5 in our format)
            # Count days since then
            days_since_2000 = 0
            
            # Add days for complete years
            for y in range(2000, year):
                if (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0):
                    days_since_2000 += 366  # leap year
                else:
                    days_since_2000 += 365
            
            # Add days for complete months in current year
            days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            if (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0):
                days_in_month[1] = 29  # February in leap year
            
            for m in range(1, month):
                days_since_2000 += days_in_month[m - 1]
            
            # Add days in current month
            days_since_2000 += day - 1
            
            # Calculate weekday (Jan 1, 2000 was Saturday = 5)
            weekday = (5 + days_since_2000) % 7
        
        # Initialize DS3231 RTC
        i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)
        rtc = DS3231(i2c)
        
        # Set time on DS3231
        success = rtc.datetime((year, month, day, weekday, hour, minute, second, 0))
        
        if success:
            weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
            print(f"DS3231 time set: {year}-{month:02d}-{day:02d} {weekdays[weekday]} {hour:02d}:{minute:02d}:{second:02d}")
            print("Time saved to DS3231 RTC with battery backup")
            return True
        else:
            print("Failed to set DS3231 time - check wiring and connections")
            return False
            
    except Exception as e:
        print(f"Error setting DS3231 time: {e}")
        print("Check DS3231 wiring: SDA->GP4, SCL->GP5, VCC->3.3V, GND->GND")
        return False

def show_time():
    """Show current DS3231 RTC time"""
    try:
        # Initialize DS3231 RTC
        i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)
        rtc = DS3231(i2c)
        
        current_time = rtc.datetime()
        year, month, day, weekday, hour, minute, second, _ = current_time
        weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        print(f"DS3231 time: {year}-{month:02d}-{day:02d} {weekdays[weekday]} {hour:02d}:{minute:02d}:{second:02d}")
        
        if year < 2020:
            print("⚠️  Time appears to be unset - run set_time() to configure DS3231")
        
    except Exception as e:
        print(f"Error reading DS3231 time: {e}")
        print("Check DS3231 wiring: SDA->GP4, SCL->GP5, VCC->3.3V, GND->GND")

def test_relay(station_number):
    """Test a single relay station (1-4)"""
    if station_number not in [1, 2, 3, 4]:
        print(f"Error: Invalid station number {station_number}. Use 1-4.")
        return False
    
    try:
        # Pin mapping: Station 1->GP13, Station 2->GP12, Station 3->GP11, Station 4->GP10
        pin_map = {1: 13, 2: 12, 3: 11, 4: 10}
        pin_num = pin_map[station_number]
        
        relay = Pin(pin_num, Pin.OUT)
        
        print(f"Testing Station {station_number} (GP{pin_num})...")
        print("Turning relay ON...")
        relay.on()
        time.sleep(2)  # Keep on for 2 seconds
        
        print("Turning relay OFF...")
        relay.off()
        time.sleep(1)
        
        print(f"✅ Station {station_number} relay test complete!")
        print("You should have heard two relay clicks (on/off)")
        return True
        
    except Exception as e:
        print(f"❌ Error testing Station {station_number}: {e}")
        return False

def test_all_relays():
    """Test all 4 relay stations in sequence"""
    print("🔧 Testing all relay stations...")
    print("You should hear relay clicks for each station")
    print("=" * 40)
    
    success_count = 0
    for station in range(1, 5):
        if test_relay(station):
            success_count += 1
        time.sleep(1)  # Pause between stations
        
    print("=" * 40)
    print(f"Relay test complete: {success_count}/4 stations successful")
    
    if success_count == 4:
        print("✅ All relays working correctly!")
    else:
        print("⚠️  Some relays may have issues - check wiring and connections")
        
    print("\n💡 Next steps:")
    print("1. Connect solenoid valves if relays are working")
    print("2. Set time with: set_time(2025, 10, 6, 14, 30, 0)")
    print("3. Configure schedules in main.py")
    print("4. Comment out MANUAL_MODE for auto-operation")

def check_disk_space():
    """Check available disk space and log file size"""
    try:
        import uos
        
        # Get total and free space
        statvfs = uos.statvfs('/')
        total_space = statvfs[0] * statvfs[2]  # block size * total blocks
        free_space = statvfs[0] * statvfs[3]   # block size * free blocks
        used_space = total_space - free_space
        
        print(f"Disk Space:")
        print(f"  Total: {total_space // 1024} KB")
        print(f"  Used:  {used_space // 1024} KB")
        print(f"  Free:  {free_space // 1024} KB")
        
        # Check log file size if it exists
        try:
            log_size = uos.stat(LOG_FILE)[6]
            print(f"Log file size: {log_size // 1024} KB")
            print(f"Log file limit: {MAX_LOG_SIZE // 1024} KB")
            
            if log_size > MAX_LOG_SIZE:
                print("⚠️  Log file is over size limit - will be rotated")
        except OSError:
            print("Log file doesn't exist yet")
            
        # Show warning if low space
        if free_space < 100000:  # Less than 100KB
            print("⚠️  WARNING: Low disk space!")
            
    except Exception as e:
        print(f"Error checking disk space: {e}")

def clean_logs():
    """Manually clean/rotate the log file"""
    try:
        import uos
        
        # Check current log size
        try:
            log_size = uos.stat(LOG_FILE)[6]
            print(f"Current log size: {log_size // 1024} KB")
        except OSError:
            print("No log file found")
            return
        
        # Read last 50 lines
        with open(LOG_FILE, "r") as f:
            all_lines = f.readlines()
            lines_to_keep = all_lines[-50:] if len(all_lines) > 50 else all_lines
        
        # Backup old log
        try:
            with open("watering_old.log", "w") as f:
                f.writelines(all_lines[:-50] if len(all_lines) > 50 else [])
        except:
            pass  # Ignore backup errors
        
        # Write new smaller log
        with open(LOG_FILE, "w") as f:
            f.writelines(lines_to_keep)
            f.write(f"[MANUAL] Log cleaned manually - kept {len(lines_to_keep)} recent entries\n")
        
        print(f"Log cleaned - kept {len(lines_to_keep)} recent entries")
        check_disk_space()
        
    except Exception as e:
        print(f"Error cleaning logs: {e}")

# Auto-start the system
if __name__ == "__main__":
    # Comment out next line to enable auto-start:
    # MANUAL_MODE = True
    
    try:
        if 'MANUAL_MODE' in globals():
            print("Manual mode - system not started automatically")
            print("To set time: set_time(2025, 10, 6, 14, 30, 0)")
            print("To show time: show_time()")
            print("To start: system = SimpleWateringSystem(); system.run()")
        else:
            # Auto-start system
            system = SimpleWateringSystem()
            system.run()
            
    except Exception as e:
        print(f"CRITICAL ERROR during startup: {e}")
        print("\nFalling back to manual mode:")
        print("set_time(2025, 10, 6, 14, 30, 0)  # Set current time")
        print("system = SimpleWateringSystem()   # Create system")
        print("system.run()                      # Start watering")