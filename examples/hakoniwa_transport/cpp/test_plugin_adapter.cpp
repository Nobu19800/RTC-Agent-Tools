#define main drone_adapter_entry_point
#include "DroneJoystickAdapter.cpp"
#undef main
#include "DronePduSerializers.cpp"
#include "../HakoniwaTransport.cpp"

#include <gtest/gtest.h>

namespace {
std::vector<char> pdu;
int read_result = 0;
int write_result = 0;
}

extern "C" int hako_initialize_for_external() { return 0; }

extern "C" int hako_asset_pdu_read(const char* robot, HakoPduChannelIdType channel,
                                   char* buffer, size_t size)
{
  EXPECT_STREQ(robot, "Drone");
  EXPECT_EQ(channel, 7);
  if (read_result != 0) return read_result;
  if (size != pdu.size()) return -1;
  std::copy(pdu.begin(), pdu.end(), buffer);
  return 0;
}

extern "C" int hako_asset_pdu_write(const char* robot, HakoPduChannelIdType channel,
                                    const char* buffer, size_t size)
{
  EXPECT_STREQ(robot, "Drone");
  EXPECT_EQ(channel, 7);
  if (write_result != 0) return write_result;
  pdu.assign(buffer, buffer + size);
  return 0;
}

TEST(DroneJoystickAdapter, RegistersDesignedNameAndPortsAndWaitsWithoutInput)
{
  char program[] = "drone-plugin-tests";
  char option[] = "-o";
  char config[] = "naming.enable:NO";
  char* argv[] = {program, option, config, nullptr};
  auto* manager = RTC::Manager::init(3, argv);
  manager->activateManager();
  register_adapter(manager);
  auto* rtc = dynamic_cast<Adapter*>(manager->getComponent("DroneJoystickAdapter0"));
  ASSERT_NE(rtc, nullptr);
  EXPECT_STREQ(rtc->getInstanceName(), "DroneJoystickAdapter0");
  RTC::PortServiceList_var ports = rtc->get_ports();
  EXPECT_EQ(ports->length(), 8U);
  EXPECT_EQ(rtc->onActivated(0), RTC::RTC_OK);
  EXPECT_EQ(rtc->onExecute(0), RTC::RTC_OK);
}

TEST(DronePduSerializers, RoundTripsPoseAndAllCommands)
{
  DronePduSerializersInit(nullptr);
  PduCodec<DroneControl::TimedPose> pose;
  DroneControl::TimedPose pose_input{}, pose_output{};
  pose_input.x = 1.5;
  pose_input.yaw = -0.25;
  ASSERT_TRUE(pose.serialize(pose_input));
  ASSERT_TRUE(pose.deserialize(pose_output));
  EXPECT_DOUBLE_EQ(pose_output.x, 1.5);
  EXPECT_DOUBLE_EQ(pose_output.yaw, -0.25);

  const auto round_trip = [](auto input, auto get_speed) {
    using Value = decltype(input);
    PduCodec<Value> sender, receiver;
    input.status = {true, false, 42};
    input.speed = 2.5;
    ASSERT_TRUE(sender.serialize(input));
    std::vector<unsigned char> bytes(sender.getDataLength());
    sender.readData(bytes.data(), bytes.size());
    Value output{};
    receiver.writeData(bytes.data(), bytes.size() - 1);
    EXPECT_FALSE(receiver.deserialize(output));
    receiver.writeData(bytes.data(), bytes.size());
    ASSERT_TRUE(receiver.deserialize(output));
    EXPECT_TRUE(output.status.request);
    EXPECT_FALSE(output.status.result);
    EXPECT_EQ(output.status.result_code, 42);
    EXPECT_DOUBLE_EQ(get_speed(output), 2.5);
    bytes[0] ^= 0xff;
    receiver.writeData(bytes.data(), bytes.size());
    EXPECT_FALSE(receiver.deserialize(output));
  };
  const auto speed = [](const auto& value) { return value.speed; };
  round_trip(DroneControl::TimedTakeoff{}, speed);
  round_trip(DroneControl::TimedMove{}, speed);
  round_trip(DroneControl::TimedLand{}, speed);
}

TEST(HakoniwaTransport, PushAndPullWithValidationAndBackendErrors)
{
  HakoniwaTransportInit(nullptr);
  PduWriter writer;
  PduReader reader;
  coil::Properties config;
  SDOPackage::NVList properties;
  EXPECT_FALSE(writer.subscribeInterface(properties));
  config.setProperty("dataport.hakoniwa.robot", "Drone");
  config.setProperty("dataport.hakoniwa.channel", "7x");
  config.setProperty("dataport.hakoniwa.pdu_size", "4");
  NVUtil::copyFromProperties(properties, config);
  EXPECT_FALSE(writer.subscribeInterface(properties));
  config.setProperty("dataport.hakoniwa.channel", "7");
  NVUtil::copyFromProperties(properties, config);
  ASSERT_TRUE(writer.subscribeInterface(properties));
  ASSERT_TRUE(reader.subscribeInterface(properties));

  using Status = RTC::DataPortStatus;
  const unsigned char payload[]{1, 2, 3, 4};
  RTC::ByteData sent, received;
  EXPECT_EQ(writer.put(sent), Status::PORT_ERROR);
  sent.writeData(payload, sizeof(payload));
  EXPECT_EQ(writer.put(sent), Status::PORT_OK);
  EXPECT_EQ(reader.get(received), Status::PORT_OK);
  EXPECT_EQ(received.getDataLength(), sizeof(payload));
  EXPECT_EQ(std::memcmp(received.getBuffer(), payload, sizeof(payload)), 0);
  write_result = -1;
  read_result = -1;
  EXPECT_EQ(writer.put(sent), Status::PORT_ERROR);
  EXPECT_EQ(reader.get(received), Status::BUFFER_EMPTY);
  write_result = read_result = 0;
  writer.unsubscribeInterface(properties);
  reader.unsubscribeInterface(properties);
  EXPECT_EQ(writer.put(sent), Status::CONNECTION_LOST);
  EXPECT_EQ(reader.get(received), Status::CONNECTION_LOST);
}
