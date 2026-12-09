/*
  MPU6050 DMP6 for ROS

  Digital Motion Processor or DMP performs complex motion processing tasks.
  - Fuses the data from the accel, gyro, and external magnetometer if applied, 
  compensating individual sensor noise and errors.
  - Detect specific types of motion without the need to continuously monitor 
  raw sensor data with a microcontroller.
  - Reduce workload on the microprocessor.
  - Output processed data such as quaternions, Euler angles, and gravity vectors.

  The code includes auto-calibration and offsets generator tasks. Different 
  output formats available.

  Find the full MPU6050 library documentation here:
  https://github.com/ElectronicCats/mpu6050/wiki
*/

#include "I2Cdev.h"
#include "MPU6050_6Axis_MotionApps20.h"

/* MPU6050 default I2C address is 0x68*/
MPU6050 mpu1(0x68);
MPU6050 mpu2(0x69);
//MPU6050 mpu(0x69); //Use for AD0 high
//MPU6050 mpu(0x68, &Wire1); //Use for AD0 low, but 2nd Wire (TWI/I2C) object.

/*Conversion variables*/
#define EARTH_GRAVITY_MS2 9.80665  //m/s2
#define DEG_TO_RAD        0.017453292519943295769236907684886
#define RAD_TO_DEG        57.295779513082320876798154814105

/*---MPU6050 Control/Status Variables---*/
bool DMPReady = false;  // Set true if DMP init was successful
uint8_t MPUIntStatus1;   // Holds actual interrupt status byte from MPU
uint8_t MPUIntStatus2; 

uint8_t devStatus1;
uint8_t devStatus2; // Return status after each device operation (0 = success, !0 = error)

uint16_t packetSize1;
uint16_t packetSize2; // Expected DMP packet size (default is 42 bytes)

uint8_t FIFOBuffer1[64];
uint8_t FIFOBuffer2[64]; // FIFO storage buffer

/*---MPU6050 Control/Status Variables---*/
Quaternion q1;           // [w, x, y, z]         Quaternion container
Quaternion q2;           // [w, x, y, z]         Quaternion container
VectorInt16 aa;         // [x, y, z]            Accel sensor measurements
VectorInt16 gg;         // [x, y, z]            Gyro sensor measurements
VectorInt16 aaWorld;    // [x, y, z]            World-frame accel sensor measurements
VectorInt16 ggWorld;    // [x, y, z]            World-frame gyro sensor measurements
VectorFloat gravity;    // [x, y, z]            Gravity vector
float euler[3];         // [psi, theta, phi]    Euler angle container
float ypr[3];           // [yaw, pitch, roll]   Yaw/Pitch/Roll container and gravity vector

void setup() {
  #if I2CDEV_IMPLEMENTATION == I2CDEV_ARDUINO_WIRE
    Wire.begin(1,2);
    Wire.setClock(400000); // 400kHz I2C clock. Comment on this line if having compilation difficulties
    Wire.setTimeout(25);
  #elif I2CDEV_IMPLEMENTATION == I2CDEV_BUILTIN_FASTWIRE
    Fastwire::setup(400, true);
  #endif

  Serial.begin(115200);
  Serial.println(F("Initializing I2C devices..."));
  mpu1.initialize();
  mpu2.initialize();
  Serial.println(F("Testing MPU6050 connection..."));
    if (!mpu1.testConnection()) {
        Serial.println("MPU6050 0x68 failed");
        while(true);
    }

    if (!mpu2.testConnection()) {
        Serial.println("MPU6050 0x69 failed");
        while(true);
    }
  else {
    Serial.println("Both MPU6050 connected successful");
  }
  
  /* Initializate and configure the DMP*/
  Serial.println(F("Initializing DMP..."));
  devStatus1 = mpu1.dmpInitialize();
  devStatus2 = mpu2.dmpInitialize();

  /* Supply your gyro offsets here, scaled for min sensitivity */
  mpu1.setXGyroOffset(0);
  mpu1.setYGyroOffset(0);
  mpu1.setZGyroOffset(0);

  mpu2.setXGyroOffset(0);
  mpu2.setYGyroOffset(0);
  mpu2.setZGyroOffset(0);

  /* Making sure it worked (returns 0 if so) */ 
  if ((devStatus1 == 0) && (devStatus2 == 0)) {
    //mpu1.CalibrateAccel(6);  // Calibration Time: generate offsets and calibrate our MPU6050
    mpu1.CalibrateGyro(6);
    Serial.println("These are the Active offsets: ");
    mpu1.PrintActiveOffsets();
    Serial.println(F("Enabling DMP..."));   //Turning ON DMP
    mpu1.setDMPEnabled(true);

    MPUIntStatus1 = mpu1.getIntStatus();

    /* Set the DMP Ready flag so the main loop() function knows it is okay to use it */
    Serial.println(F("DMP ready! Waiting for first interrupt..."));
    DMPReady = true;
    packetSize1 = mpu1.dmpGetFIFOPacketSize(); //Get expected DMP packet size for later comparison

    //mpu2.CalibrateAccel(6);  // Calibration Time: generate offsets and calibrate our MPU6050
    mpu2.CalibrateGyro(6);
    Serial.println("These are the Active offsets: ");
    mpu2.PrintActiveOffsets();
    Serial.println(F("Enabling DMP..."));   //Turning ON DMP
    mpu2.setDMPEnabled(true);

    MPUIntStatus2 = mpu2.getIntStatus();

    /* Set the DMP Ready flag so the main loop() function knows it is okay to use it */
    Serial.println(F("DMP ready! Waiting for first interrupt..."));
    DMPReady = true;
    packetSize2 = mpu2.dmpGetFIFOPacketSize(); //Get expected DMP packet size for later comparison
  }
  else{
    Serial.println("Initialisation failed");
    while(true);
  }
}

void loop() {
  if (!DMPReady) {
    Serial.println("DMP not ready");
    return;
  } 

  /* Read a packet from FIFO */
  if (mpu1.dmpGetCurrentFIFOPacket(FIFOBuffer1) && (mpu2.dmpGetCurrentFIFOPacket(FIFOBuffer2))) { // Get the Latest packet 
    /*Display quaternion values in easy matrix form: w x y z */
    mpu1.dmpGetQuaternion(&q1, FIFOBuffer1);
    mpu2.dmpGetQuaternion(&q2, FIFOBuffer2);
    Serial.print(q1.w, 6);
    Serial.print(",");
    Serial.print(q1.x, 6);
    Serial.print(",");
    Serial.print(q1.y, 6);
    Serial.print(",");
    Serial.print(q1.z, 6);
    Serial.print(",");
    Serial.print(q2.w, 6);
    Serial.print(",");
    Serial.print(q2.x, 6);
    Serial.print(",");
    Serial.print(q2.y, 6);
    Serial.print(",");
    Serial.println(q2.z, 6);
  }
}