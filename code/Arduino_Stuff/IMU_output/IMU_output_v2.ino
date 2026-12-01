// =====================================================================
//  S/P ESTIMATION WITH TWO MPU-6050 IMUs
//
//  Based on the original code. Input (I2C, DMP setup, calibration,
//  measurement ranges, FIFO packets) and the output timing are unchanged.
//
//  Model: both IMUs sit on the same forearm segment, so the only relative
//  rotation between them is S/P: one rotation by theta about the x-axis.
//  Both x-axes point towards the elbow.
//
//  Current state:
//    - theta from the gyroscopes only (integrated) -> drifts over time
//    - output: relative orientation as quaternion + theta in radians
//              + timestamp
//    - accelerometer correction and acceleration on the rotation axis
//      are not implemented yet
// =====================================================================

#include <ESP32Time.h>
#include "time.h"
#include <WiFi.h>

// I2C device class (I2Cdev) demonstration Arduino sketch for MPU6050 class using DMP (MotionApps v2.0)
// 6/21/2012 by Jeff Rowberg <jeff@rowberg.net>
// Updates should (hopefully) always be available at https://github.com/jrowberg/i2cdevlib
//

/* ============================================
I2Cdev device library code is placed under the MIT license
Copyright (c) 2012 Jeff Rowberg

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
===============================================
*/

// I2Cdev and MPU6050 must be installed as libraries, or else the .cpp/.h files
// for both classes must be in the include path of your project
#include "I2Cdev.h"
#include "MPU6050_6Axis_MotionApps20.h"
#include "Arduino.h"
#include <Wire.h>

ESP32Time rtc;


// class default I2C address is 0x68
// specific I2C addresses may be passed as a parameter here
// AD0 low = 0x68 (default for SparkFun breakout and InvenSense evaluation board)
// AD0 high = 0x69
MPU6050 mpu;
MPU6050 mpu2(0x69); // <-- use for AD0 high


// Wi-Fi credentials
const char *ssid = "TP-Link_2792";
const char *password = "46402516";

// NTP settings
const char *ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 3600;      // GMT+1, same offset as the original page
const int daylightOffset_sec = 0;     // adjust if DST is needed

#define LED_PIN 13 // (Arduino is 13, Teensy is 11, Teensy++ is 6)
bool blinkState = false;


// MPU control/status vars
bool dmpReady = false;  // set true if DMP init was successful
uint8_t devStatus;      // return status after each device operation (0 = success, !0 = error)
uint8_t devStatus2;      // return status after each device operation (0 = success, !0 = error)
uint16_t packetSize;    // expected DMP packet size (default is 42 bytes)
uint16_t packetSize2;    // expected DMP packet size (default is 42 bytes)
uint8_t fifoBuffer[64]; // FIFO storage buffer
uint8_t fifoBuffer2[64]; // FIFO storage buffer

// orientation/motion vars
// INPUT: raw measurements from the DMP packets (sensor units)
VectorInt16 gyro1, gyro2;    // gyro from IMU1 (0x68) and IMU2 (0x69)
VectorInt16 aa1, aa2;        // accelerometer from IMU1 and IMU2

// OUTPUT: what is written to Serial
Quaternion  qRel;            // relative orientation of IMU2 w.r.t. IMU1

// Constants for conversion from raw DMP values to SI units.
// Must match the measurement ranges set in setup():
//   setFullScaleGyroRange(MPU6050_GYRO_FS_250)  -> 131 raw units per °/s
//   setFullScaleAccelRange(MPU6050_ACCEL_FS_2)  -> 16384 raw units per g
// NOTE: accelerometer scale/offset in the DMP packets is not verified yet.
const float GYRO_LSB_PER_DEG = 131.0;     // raw units per °/s
const float ACC_LSB_PER_G    = 16384.0;   // raw units per g
const float G_SI             = 9.80665;   // gravitational acceleration [m/s^2]

// Debug output: 1 = print one labelled "DBG" line per packet, 0 = off.
// Turn OFF when the ROS node reads the output, or it will fail to parse.
#define DEBUG_PRINT 0


// State that must be kept between samples
float theta = 0.0;                // S/P angle [rad]
unsigned long prevTime_us = 0;    // time of previous packet [µs]
bool firstSample = true;          // first packet has no previous time


// ================================================================
// ===                      INITIAL SETUP                       ===
// ================================================================

void setup() {
    
    // join I2C bus (I2Cdev library doesn't do this automatically)
    #if I2CDEV_IMPLEMENTATION == I2CDEV_ARDUINO_WIRE
    
        Wire.begin(1,2);
        Wire.setClock(400000); // 400kHz I2C clock. Comment this line if having compilation difficulties
        Wire.setTimeout(25);
    #elif I2CDEV_IMPLEMENTATION == I2CDEV_BUILTIN_FASTWIRE
        Fastwire::setup(400, true);
    #endif
    
    
    // initialize serial communication
    // (115200 chosen because it is required for Teapot Demo output, but it's
    // really up to you depending on your project)
    Serial.begin(115200);

    // initialize device
    Serial.println(F("Initializing I2C devices..."));
    mpu.initialize();
    mpu2.initialize();

    // verify connection
    Serial.println(F("Testing device connections..."));
    Serial.println(mpu.testConnection() ? F("MPU6050 connection successful") : F("MPU6050 connection failed"));
    Serial.println(mpu2.testConnection() ? F("MPU6050 2 connection successful") : F("MPU6050 connection failed"));


    // load and configure the DMP
    Serial.println(F("Initializing DMP..."));
    devStatus2 = mpu2.dmpInitialize();
    devStatus = mpu.dmpInitialize();
    
    

    // supply your own gyro offsets here, scaled for min sensitivity
    mpu.setXGyroOffset(73);
    mpu.setYGyroOffset(-53);
    mpu.setZGyroOffset(8);
    mpu.setZAccelOffset(2585); // 1688 factory default for my test chip

    // supply your own gyro offsets here, scaled for min sensitivity
    mpu2.setXGyroOffset(70);
    mpu2.setYGyroOffset(19);
    mpu2.setZGyroOffset(19);
    mpu2.setZAccelOffset(4333); // 1688 factory default for my test chip

    // make sure it worked (returns 0 if so)
    if (devStatus == 0) {
        //Calibration Time: generate offsets and calibrate our MPU6050
        mpu.CalibrateAccel(6);
        mpu.CalibrateGyro(6);
        mpu.PrintActiveOffsets();

        //Calibration Time: generate offsets and calibrate our MPU6050
        mpu2.CalibrateAccel(6);
        mpu2.CalibrateGyro(6);
        mpu2.PrintActiveOffsets();
        // turn on the DMP, now that it's ready
        Serial.println(F("Enabling DMP..."));
        mpu.setDMPEnabled(true);
        mpu2.setDMPEnabled(true);


        // set our DMP Ready flag so the main loop() function knows it's okay to use it
        Serial.println(F("DMP ready! Waiting for first interrupt..."));
        dmpReady = true;

        // get expected DMP packet size for later comparison
        packetSize = mpu.dmpGetFIFOPacketSize();
        packetSize2 = mpu2.dmpGetFIFOPacketSize();
    } else {
        // ERROR!
        // 1 = initial memory load failed
        // 2 = DMP configuration updates failed
        // (if it's going to break, usually the code will be 1)
        Serial.print(F("DMP Initialization failed (code "));
        Serial.println(devStatus);
        Serial.print(F("DMP Initialization failed (code "));
        Serial.print(devStatus2);
        Serial.println(F(")"));
    }

    // configure LED for output
    pinMode(LED_PIN, OUTPUT);
    mpu.setFullScaleGyroRange(MPU6050_GYRO_FS_250);
    mpu2.setFullScaleGyroRange(MPU6050_GYRO_FS_250);
    mpu.setFullScaleAccelRange(MPU6050_ACCEL_FS_2);
    mpu2.setFullScaleAccelRange(MPU6050_ACCEL_FS_2);

    // Connect to Wi-Fi
    Serial.printf("Connecting to %s", ssid);
    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(50);
        Serial.print(".");
    }
    Serial.println(" connected!");

    // Get the time digitally from the NTP server
    configTime(gmtOffset_sec, daylightOffset_sec, ntpServer);

    struct tm timeinfo;
    if (!getLocalTime(&timeinfo, 15000)) {  // wait up to 15 s
        Serial.println("Failed to obtain time from NTP!");
        return;
    }

    // Sync the ESP32 internal RTC with the epoch time received.
    // ESP32Time anchors its millisecond/microsecond counters to this moment.
    time_t now = time(nullptr);
    rtc.setTime(now);
    Serial.println("Time synced over NTP.");
    

    // Wi-Fi is no longer needed
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
}
 


// ================================================================
// ===                    MAIN PROGRAM LOOP                     ===
// ================================================================


void loop() {
    // if programming failed, don't try to do anything
    if (!dmpReady) return;
    // read a packet from FIFO
    if (mpu.dmpGetCurrentFIFOPacket(fifoBuffer) && mpu2.dmpGetCurrentFIFOPacket(fifoBuffer2)) { // Get the Latest packet

        // -------------------------------------------------------------
        // INPUT: Read raw gyro and accelerometer from DMP packets
        // -------------------------------------------------------------
        mpu.dmpGetGyro(&gyro1, fifoBuffer);
        mpu2.dmpGetGyro(&gyro2, fifoBuffer2);
        mpu.dmpGetAccel(&aa1, fifoBuffer);
        mpu2.dmpGetAccel(&aa2, fifoBuffer2);


        // -------------------------------------------------------------
        // INPUT IN SI UNITS
        // Gyro:          raw / 131 -> °/s, * DEG_TO_RAD -> rad/s
        // Accelerometer: raw / 16384 -> g, * 9.80665 -> m/s^2
        // -------------------------------------------------------------
        VectorFloat w1(gyro1.x / GYRO_LSB_PER_DEG * DEG_TO_RAD,
                       gyro1.y / GYRO_LSB_PER_DEG * DEG_TO_RAD,
                       gyro1.z / GYRO_LSB_PER_DEG * DEG_TO_RAD);   // IMU1 gyro [rad/s]
        VectorFloat w2(gyro2.x / GYRO_LSB_PER_DEG * DEG_TO_RAD,
                       gyro2.y / GYRO_LSB_PER_DEG * DEG_TO_RAD,
                       gyro2.z / GYRO_LSB_PER_DEG * DEG_TO_RAD);   // IMU2 gyro [rad/s]
        VectorFloat f1(aa1.x / ACC_LSB_PER_G * G_SI,
                       aa1.y / ACC_LSB_PER_G * G_SI,
                       aa1.z / ACC_LSB_PER_G * G_SI);               // IMU1 accelerometer [m/s^2]
        VectorFloat f2(aa2.x / ACC_LSB_PER_G * G_SI,
                       aa2.y / ACC_LSB_PER_G * G_SI,
                       aa2.z / ACC_LSB_PER_G * G_SI);               // IMU2 accelerometer [m/s^2]

        // -------------------------------------------------------------
        // CALCULATION
        // -------------------------------------------------------------

        // -------------------------------------------------------------
        // TIME SINCE PREVIOUS PACKET (dt)
        // micros() overflows after ~71 min; unsigned subtraction
        // still gives the correct difference.
        // -------------------------------------------------------------
        unsigned long now_us = micros();
        float dt = (now_us - prevTime_us) * 1e-6;   // [s]
        prevTime_us = now_us;
        if (firstSample) {         // no previous packet: no change
            dt = 0.0;
            firstSample = false;
        }

        // -------------------------------------------------------------
        // THETA FROM GYROSCOPES
        // Both x-axes point towards the elbow. If the whole forearm
        // rotates, both gyros measure the same and the difference is 0.
        // Only S/P gives a difference.
        // -------------------------------------------------------------
        float thetaDot = w2.x - w1.x;     // [rad/s]
        theta += thetaDot * dt;           // [rad]

        // -------------------------------------------------------------
        // RELATIVE ORIENTATION AS QUATERNION
        // A rotation by the angle a about an axis n (unit vector) is the
        // quaternion  (w, x, y, z) = (cos(a/2), sin(a/2) * n).
        // Here the only rotation is theta about the x-axis, n = (1, 0, 0):
        //   qRel = (cos(theta/2), sin(theta/2), 0, 0)
        // theta = 0 (at startup) gives qRel = (1, 0, 0, 0): no rotation.
        // y and z are always 0, because the model only allows S/P.
        // -------------------------------------------------------------
        qRel = Quaternion(cos(theta / 2.0),   // w
                          sin(theta / 2.0),   // x
                          0.0,                // y
                          0.0);               // z

        // -------------------------------------------------------------
        // DEBUG: one labelled line per packet (see DEBUG_PRINT at the top)
        // -------------------------------------------------------------
        #if DEBUG_PRINT
        Serial.printf("DBG |f1|: %.2f  f1.x: %.2f  f1.y: %.2f  f1.z: %.2f  dt: %.4f  theta[deg]: %.2f\n",
                      sqrt(f1.x*f1.x + f1.y*f1.y + f1.z*f1.z),
                      f1.x, f1.y, f1.z,
                      dt,
                      theta * RAD_TO_DEG);
        #endif

        // -------------------------------------------------------------
        // OUTPUT: quaternion (x, y, z, w — same order as the original
        // code), theta [rad] and timestamp. 5 decimals (Serial.print
        // gives only 2 by default).
        // -------------------------------------------------------------
        Serial.print(qRel.x, 5);
        Serial.print(",");
        Serial.print(qRel.y, 5);
        Serial.print(",");
        Serial.print(qRel.z, 5);
        Serial.print(",");
        Serial.print(qRel.w, 5);
        Serial.print(",");
        Serial.print(theta, 5);
        Serial.print(",");
        Serial.printf("%lu.%06lu\n", rtc.getLocalEpoch(), rtc.getMicros());
        


        // blink LED to indicate activity
        blinkState = !blinkState;
        digitalWrite(LED_PIN, blinkState);
    }
}