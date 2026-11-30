#include <rtm/ByteData.h>
#include <rtm/InPortConsumer.h>
#include <rtm/Manager.h>
#include <rtm/NVUtil.h>
#include <rtm/OutPortConsumer.h>
#include <hako_asset.h>

#include <charconv>
#include <mutex>
#include <string>
#include <vector>

namespace {
// Foundation's external attachment is shared by all connections in this process.
bool attach()
{
  static std::mutex mutex;
  static bool attached = false;
  const std::lock_guard<std::mutex> lock(mutex);
  if (!attached) attached = hako_initialize_for_external() == 0;
  return attached;
}

bool parse_number(const std::string& value, int& result)
{
  const auto* end = value.data() + value.size();
  const auto parsed = std::from_chars(value.data(), end, result);
  return parsed.ec == std::errc{} && parsed.ptr == end;
}

class Endpoint {
public:
  bool subscribe(const SDOPackage::NVList& properties)
  {
    coil::Properties config;
    NVUtil::copyToProperties(config, properties);
    robot_ = config.getProperty("dataport.hakoniwa.robot");
    connected_ = !robot_.empty()
        && parse_number(config.getProperty("dataport.hakoniwa.channel"), channel_) && channel_ >= 0
        && parse_number(config.getProperty("dataport.hakoniwa.pdu_size"), capacity_)
        && capacity_ > 0 && attach();
    return connected_;
  }

  void disconnect() { connected_ = false; }

  RTC::DataPortStatus put(RTC::ByteData& data) const
  {
    if (!connected_) return RTC::DataPortStatus::CONNECTION_LOST;
    if (data.getDataLength() != static_cast<unsigned long>(capacity_))
      return RTC::DataPortStatus::PORT_ERROR;
    return hako_asset_pdu_write(robot_.c_str(), channel_,
                               reinterpret_cast<const char*>(data.getBuffer()), capacity_) == 0
        ? RTC::DataPortStatus::PORT_OK : RTC::DataPortStatus::PORT_ERROR;
  }

  RTC::DataPortStatus get(RTC::ByteData& data) const
  {
    if (!connected_) return RTC::DataPortStatus::CONNECTION_LOST;
    std::vector<unsigned char> bytes(capacity_);
    if (hako_asset_pdu_read(robot_.c_str(), channel_,
                            reinterpret_cast<char*>(bytes.data()), capacity_) != 0)
      return RTC::DataPortStatus::BUFFER_EMPTY;
    data.writeData(bytes.data(), bytes.size());
    return RTC::DataPortStatus::PORT_OK;
  }

private:
  std::string robot_;
  int channel_{};
  int capacity_{};
  bool connected_{};
};

// OpenRTM's OutPort pushes to an asset and its InPort pulls from an asset.
class PduWriter final : public RTC::InPortConsumer {
public:
  void init(coil::Properties&) override {}
  void publishInterfaceProfile(SDOPackage::NVList&) override {}
  bool subscribeInterface(const SDOPackage::NVList& properties) override { return endpoint_.subscribe(properties); }
  void unsubscribeInterface(const SDOPackage::NVList&) override { endpoint_.disconnect(); }
  RTC::DataPortStatus put(RTC::ByteData& data) override { return endpoint_.put(data); }
private:
  Endpoint endpoint_;
};

class PduReader final : public RTC::OutPortConsumer {
public:
  void init(coil::Properties&) override {}
  void setBuffer(RTC::CdrBufferBase*) override {}
  void setListener(RTC::ConnectorInfo&, RTC::ConnectorListenersBase*) override {}
  bool subscribeInterface(const SDOPackage::NVList& properties) override { return endpoint_.subscribe(properties); }
  void unsubscribeInterface(const SDOPackage::NVList&) override { endpoint_.disconnect(); }
  RTC::DataPortStatus get(RTC::ByteData& data) override { return endpoint_.get(data); }
private:
  Endpoint endpoint_;
};
}

extern "C" DLL_EXPORT void HakoniwaTransportInit(RTC::Manager*)
{
  RTC::InPortConsumerFactory::instance().addFactory(
      "hakoniwa", coil::Creator<RTC::InPortConsumer, PduWriter>, coil::Destructor<RTC::InPortConsumer, PduWriter>);
  RTC::OutPortConsumerFactory::instance().addFactory(
      "hakoniwa", coil::Creator<RTC::OutPortConsumer, PduReader>, coil::Destructor<RTC::OutPortConsumer, PduReader>);
}
