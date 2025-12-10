/**
 * Keyboard Control and WebSocket Communication
 *
 * Handles keyboard input and sends velocity commands via SocketIO.
 */

// Initialize SocketIO connection
const socket = io();

// Active keys set (tracks currently pressed keys)
const activeKeys = new Set();
let currentSpeed = 0.5; // Default 50%

// Command sending interval (ms) - must be faster than watchdog timeout
const COMMAND_INTERVAL = 100; // Send commands every 100ms (10 Hz)
let commandTimer = null;

// UI elements
const connectionStatus = document.getElementById('connection-status');
const statusText = document.getElementById('status-text');
const statusDot = connectionStatus.querySelector('.dot');
const speedSlider = document.getElementById('speed-slider');
const speedValue = document.getElementById('speed-value');
const emergencyStopBtn = document.getElementById('emergency-stop-btn');
const vxDisplay = document.getElementById('vx-value');
const vyDisplay = document.getElementById('vy-value');
const vthetaDisplay = document.getElementById('vtheta-value');

// Valid control keys (case-insensitive)
const validKeys = new Set([
    'w', 's', 'a', 'd', 'q', 'e',
    'arrowup', 'arrowdown', 'arrowleft', 'arrowright',
    ' '  // Space for emergency stop
]);

// Number keys for speed adjustment (1-5 = 20%-100%)
const speedKeys = {
    '1': 20,
    '2': 40,
    '3': 60,
    '4': 80,
    '5': 100
};

/**
 * Update connection status UI
 */
function updateConnectionStatus(connected) {
    if (connected) {
        statusDot.classList.remove('offline');
        statusDot.classList.add('online');
        statusText.textContent = 'Connected';
    } else {
        statusDot.classList.remove('online');
        statusDot.classList.add('offline');
        statusText.textContent = 'Disconnected';
    }
}

/**
 * Update velocity display
 */
function updateVelocityDisplay(vx, vy, vtheta) {
    vxDisplay.textContent = vx.toFixed(2);
    vyDisplay.textContent = vy.toFixed(2);
    vthetaDisplay.textContent = vtheta.toFixed(2);
}

/**
 * Calculate velocity from active keys
 */
function calculateVelocity() {
    let vx = 0.0;
    let vy = 0.0;
    let vtheta = 0.0;

    // Forward/backward
    if (activeKeys.has('w') || activeKeys.has('arrowup')) {
        vx += 1.0;
    }
    if (activeKeys.has('s') || activeKeys.has('arrowdown')) {
        vx -= 1.0;
    }

    // Strafe left/right
    if (activeKeys.has('q')) {
        vy += 1.0;
    }
    if (activeKeys.has('e')) {
        vy -= 1.0;
    }

    // Rotate left/right
    if (activeKeys.has('a') || activeKeys.has('arrowleft')) {
        vtheta += 1.0;
    }
    if (activeKeys.has('d') || activeKeys.has('arrowright')) {
        vtheta -= 1.0;
    }

    // Apply speed multiplier
    vx *= currentSpeed;
    vy *= currentSpeed;
    vtheta *= currentSpeed;

    return { vx, vy, vtheta };
}

/**
 * Send velocity command based on current active keys
 */
function sendVelocityCommand() {
    const vel = calculateVelocity();

    // Send keydown event to server (reuse existing handler)
    socket.emit('keydown', {
        key: Array.from(activeKeys)[0] || 'w', // Send any active key
        speed: currentSpeed
    });

    // Update velocity display
    updateVelocityDisplay(vel.vx, vel.vy, vel.vtheta);
}

/**
 * Start periodic command sending
 */
function startCommandTimer() {
    // Don't start if already running
    if (commandTimer !== null) {
        return;
    }

    // Send commands periodically while keys are active
    commandTimer = setInterval(() => {
        if (activeKeys.size > 0) {
            sendVelocityCommand();
        } else {
            stopCommandTimer();
        }
    }, COMMAND_INTERVAL);
}

/**
 * Stop periodic command sending
 */
function stopCommandTimer() {
    if (commandTimer !== null) {
        clearInterval(commandTimer);
        commandTimer = null;
    }
}

/**
 * Handle keydown event
 */
function handleKeyDown(event) {
    const key = event.key.toLowerCase();

    // Prevent default behavior for control keys
    if (validKeys.has(key) || speedKeys.hasOwnProperty(key)) {
        event.preventDefault();
    }

    // Emergency stop on space
    if (key === ' ') {
        handleEmergencyStop();
        return;
    }

    // Speed adjustment with number keys
    if (speedKeys.hasOwnProperty(key)) {
        const newSpeed = speedKeys[key];
        speedSlider.value = newSpeed;
        updateSpeed(newSpeed);
        return;
    }

    // Ignore if not a valid control key
    if (!validKeys.has(key)) {
        return;
    }

    // Ignore if already pressed (key repeat)
    if (activeKeys.has(key)) {
        return;
    }

    // Add to active keys
    activeKeys.add(key);

    // Start periodic command timer if not already running
    startCommandTimer();

    // Send initial keydown event to server
    socket.emit('keydown', {
        key: key,
        speed: currentSpeed
    });

    // Update velocity display
    const vel = calculateVelocity();
    updateVelocityDisplay(vel.vx, vel.vy, vel.vtheta);
}

/**
 * Handle keyup event
 */
function handleKeyUp(event) {
    const key = event.key.toLowerCase();

    // Ignore if not a valid control key
    if (!validKeys.has(key) && key !== ' ') {
        return;
    }

    // Remove from active keys
    activeKeys.delete(key);

    // Stop timer if no keys are active
    if (activeKeys.size === 0) {
        stopCommandTimer();
    }

    // Send keyup event to server
    socket.emit('keyup', {
        key: key,
        speed: currentSpeed
    });

    // Update velocity display
    const vel = calculateVelocity();
    updateVelocityDisplay(vel.vx, vel.vy, vel.vtheta);
}

/**
 * Handle emergency stop
 */
function handleEmergencyStop() {
    console.log('Emergency stop triggered!');
    activeKeys.clear();
    stopCommandTimer();
    socket.emit('emergency_stop');
    updateVelocityDisplay(0, 0, 0);
}

/**
 * Update speed from slider
 */
function updateSpeed(value) {
    currentSpeed = value / 100.0;
    speedValue.textContent = value;

    // If keys are active, update velocity
    if (activeKeys.size > 0) {
        const vel = calculateVelocity();
        socket.emit('keydown', {
            key: Array.from(activeKeys)[0],  // Send any active key to trigger update
            speed: currentSpeed
        });
        updateVelocityDisplay(vel.vx, vel.vy, vel.vtheta);
    }
}

/**
 * Stop robot when window loses focus (safety feature)
 */
function handleWindowBlur() {
    if (activeKeys.size > 0) {
        console.log('Window lost focus - stopping robot');
        handleEmergencyStop();
    }
}

// ============================================================================
// Event Listeners
// ============================================================================

// Keyboard events
document.addEventListener('keydown', handleKeyDown);
document.addEventListener('keyup', handleKeyUp);

// Window blur (safety)
window.addEventListener('blur', handleWindowBlur);

// Speed slider
speedSlider.addEventListener('input', (event) => {
    updateSpeed(parseInt(event.target.value));
});

// Emergency stop button
emergencyStopBtn.addEventListener('click', handleEmergencyStop);

// SocketIO events
socket.on('connect', () => {
    console.log('Connected to server');
    updateConnectionStatus(true);
});

socket.on('disconnect', () => {
    console.log('Disconnected from server');
    updateConnectionStatus(false);
    activeKeys.clear();
    stopCommandTimer();
    updateVelocityDisplay(0, 0, 0);
});

socket.on('connection_status', (data) => {
    console.log('Connection status:', data);
});

// Initialize
console.log('Keyboard control initialized');
updateConnectionStatus(false);
