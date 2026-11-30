#include "DroneControl.hh"
#include "Pdu.hpp"

#include <rtm/ByteDataStreamBase.h>
#include <rtm/Manager.h>
#include <geometry_msgs/pdu_ctype_Twist.h>
#include <hako_msgs/pdu_ctype_HakoDroneCmdLand.h>
#include <hako_msgs/pdu_ctype_HakoDroneCmdMove.h>
#include <hako_msgs/pdu_ctype_HakoDroneCmdTakeoff.h>

#include <algorithm>

namespace {
template<class Header>
void copy_status(const DroneControl::CommandState& source, Header& target)
{
  target.request = source.request;
  target.result = source.result;
  target.result_code = source.result_code;
}

template<class Header>
DroneControl::CommandState status_from(const Header& source)
{
  return {static_cast<bool>(source.request), static_cast<bool>(source.result), source.result_code};
}

template<class T>
struct PduMapping;

template<>
struct PduMapping<DroneControl::TimedPose> {
  using Wire = Hako_Twist;
  static constexpr std::size_t capacity = 72;
  static void encode(const DroneControl::TimedPose& src, Wire& dst)
  {
    dst.linear.x = src.x; dst.linear.y = src.y; dst.linear.z = src.z;
    dst.angular.x = src.roll; dst.angular.y = src.pitch; dst.angular.z = src.yaw;
  }
  static void decode(const Wire& src, DroneControl::TimedPose& dst)
  {
    dst.x = src.linear.x; dst.y = src.linear.y; dst.z = src.linear.z;
    dst.roll = src.angular.x; dst.pitch = src.angular.y; dst.yaw = src.angular.z;
  }
};

template<>
struct PduMapping<DroneControl::TimedTakeoff> {
  using Wire = Hako_HakoDroneCmdTakeoff;
  static constexpr std::size_t capacity = 88;
  static void encode(const DroneControl::TimedTakeoff& src, Wire& dst)
  {
    copy_status(src.status, dst.header);
    dst.height = src.height; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
  static void decode(const Wire& src, DroneControl::TimedTakeoff& dst)
  {
    dst.status = status_from(src.header);
    dst.height = src.height; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
};

template<>
struct PduMapping<DroneControl::TimedMove> {
  using Wire = Hako_HakoDroneCmdMove;
  static constexpr std::size_t capacity = 104;
  static void encode(const DroneControl::TimedMove& src, Wire& dst)
  {
    copy_status(src.status, dst.header);
    dst.x = src.x; dst.y = src.y; dst.z = src.z; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
  static void decode(const Wire& src, DroneControl::TimedMove& dst)
  {
    dst.status = status_from(src.header);
    dst.x = src.x; dst.y = src.y; dst.z = src.z; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
};

template<>
struct PduMapping<DroneControl::TimedLand> {
  using Wire = Hako_HakoDroneCmdLand;
  static constexpr std::size_t capacity = 88;
  static void encode(const DroneControl::TimedLand& src, Wire& dst)
  {
    copy_status(src.status, dst.header);
    dst.height = src.height; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
  static void decode(const Wire& src, DroneControl::TimedLand& dst)
  {
    dst.status = status_from(src.header);
    dst.height = src.height; dst.speed = src.speed; dst.yaw_deg = src.yaw_deg;
  }
};

template<class Value>
class PduCodec final : public RTC::ByteDataStream<Value> {
  using Mapping = PduMapping<Value>;
  using Wire = typename Mapping::Wire;
public:
  bool serialize(const Value& value) override
  {
    Wire wire{};
    Mapping::encode(value, wire);
    bytes_ = drone::encode<Wire, Mapping::capacity>(wire);
    length_ = bytes_.size();
    return true;
  }

  bool deserialize(Value& value) override
  {
    if (length_ != bytes_.size()) return false;
    const auto wire = drone::decode<Wire>(bytes_);
    if (!wire) return false;
    value = {};
    Mapping::decode(*wire, value);
    return true;
  }

  void writeData(const unsigned char* data, unsigned long length) override
  {
    length_ = length == bytes_.size() ? length : 0;
    if (length_) std::memcpy(bytes_.data(), data, length_);
  }

  void readData(unsigned char* data, unsigned long length) const override
  {
    std::memcpy(data, bytes_.data(), std::min(length, length_));
  }

  unsigned long getDataLength() const override { return length_; }

private:
  drone::Payload<Wire, Mapping::capacity> bytes_{};
  unsigned long length_{};
};

template<class Value>
void register_codec(const char* name)
{
  RTC::addSerializer<Value, PduCodec<Value>>(name);
}
}

extern "C" DLL_EXPORT void DronePduSerializersInit(RTC::Manager*)
{
  register_codec<DroneControl::TimedPose>("hakoniwa:drone:pose:legacy");
  register_codec<DroneControl::TimedTakeoff>("hakoniwa:drone:takeoff:legacy");
  register_codec<DroneControl::TimedMove>("hakoniwa:drone:move:legacy");
  register_codec<DroneControl::TimedLand>("hakoniwa:drone:land:legacy");
}
