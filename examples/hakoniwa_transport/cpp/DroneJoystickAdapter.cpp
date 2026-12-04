#include "Control.hpp"
#include "DroneControl.hh"

#include <rtm/idl/BasicDataTypeSkel.h>
#include <rtm/DataFlowComponentBase.h>
#include <rtm/DataInPort.h>
#include <rtm/DataOutPort.h>
#include <rtm/Manager.h>

#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>

namespace {
using Clock = std::chrono::steady_clock;
enum class Command { none, takeoff, move, land };

class Adapter final : public RTC::DataFlowComponentBase {
public:
  explicit Adapter(RTC::Manager* manager) : RTC::DataFlowComponentBase(manager) {}

  RTC::ReturnCode_t onInitialize() override
  {
    return addInPort("joystick", joystick_) && addInPort("pose", pose_)
        && addOutPort("takeoff", takeoff_) && addInPort("takeoff_result", takeoff_result_)
        && addOutPort("move", move_) && addInPort("move_result", move_result_)
        && addOutPort("land", land_) && addInPort("land_result", land_result_)
        ? RTC::RTC_OK : RTC::RTC_ERROR;
  }

  RTC::ReturnCode_t onActivated(RTC::UniqueId) override
  {
    pending_ = Command::none;
    airborne_ = false;
    input_time_.reset();
    return RTC::RTC_OK;
  }

  RTC::ReturnCode_t onExecute(RTC::UniqueId) override
  {
    const auto now = Clock::now();
    if (joystick_.isNew() && joystick_.read()) {
      if (axes_value_.data.length() == 2) {
        axes_ = {axes_value_.data[0], axes_value_.data[1]};
        input_time_ = now;
      } else {
        input_time_.reset();
      }
    }
    if (pending_ != Command::none) return poll_response(now);
    if (!pose_.read()) return RTC::RTC_OK;

    const auto action = read_action();
    if (action == "takeoff" && !airborne_) {
      takeoff_value_ = {};
      takeoff_value_.status.request = true;
      takeoff_value_.height = 1.0;
      takeoff_value_.speed = 0.5;
      return sent(takeoff_.write(), Command::takeoff, now);
    }
    if (action == "land" && airborne_) {
      land_value_ = {};
      land_value_.status.request = true;
      land_value_.speed = 0.5;
      return sent(land_.write(), Command::land, now);
    }
    if (!input_time_) return RTC::RTC_OK;
    const auto age = std::chrono::duration<double>(now - *input_time_).count();
    const auto target = drone::move_target(axes_[0], axes_[1], {pose_value_.x, pose_value_.y}, age, airborne_);
    if (!target) return RTC::RTC_OK;
    move_value_ = {};
    move_value_.status.request = true;
    move_value_.x = target->x;
    move_value_.y = target->y;
    move_value_.z = target->z;
    move_value_.speed = target->speed;
    return sent(move_.write(), Command::move, now);
  }

private:
  static std::string read_action()
  {
    std::ifstream file("action.request");
    std::string action;
    if (file >> action) {
      file.close();
      std::remove("action.request");
    }
    return action;
  }

  RTC::ReturnCode_t sent(bool success, Command command, Clock::time_point now)
  {
    if (!success) return RTC::RTC_ERROR;
    pending_ = command;
    request_time_ = now;
    return RTC::RTC_OK;
  }

  RTC::ReturnCode_t poll_response(Clock::time_point now)
  {
    DroneControl::CommandState status{};
    switch (pending_) {
      case Command::takeoff:
        if (takeoff_result_.read()) status = takeoff_response_.status;
        break;
      case Command::move:
        if (move_result_.read()) status = move_response_.status;
        break;
      case Command::land:
        if (land_result_.read()) status = land_response_.status;
        break;
      case Command::none: return RTC::RTC_OK;
    }
    const auto elapsed = std::chrono::duration<double>(now - request_time_).count();
    const auto result = drone::response(status.request, status.result, status.result_code, elapsed);
    if (result == drone::Response::rejected || result == drone::Response::timed_out)
      return RTC::RTC_ERROR;
    if (result == drone::Response::accepted) {
      if (pending_ != Command::move) airborne_ = pending_ == Command::takeoff;
      pending_ = Command::none;
    }
    return RTC::RTC_OK;
  }

  RTC::TimedFloatSeq axes_value_{};
  DroneControl::TimedPose pose_value_{};
  DroneControl::TimedTakeoff takeoff_value_{}, takeoff_response_{};
  DroneControl::TimedMove move_value_{}, move_response_{};
  DroneControl::TimedLand land_value_{}, land_response_{};
  RTC::InPort<RTC::TimedFloatSeq> joystick_{"joystick", axes_value_};
  RTC::InPort<DroneControl::TimedPose> pose_{"pose", pose_value_};
  RTC::OutPort<DroneControl::TimedTakeoff> takeoff_{"takeoff", takeoff_value_};
  RTC::InPort<DroneControl::TimedTakeoff> takeoff_result_{"takeoff_result", takeoff_response_};
  RTC::OutPort<DroneControl::TimedMove> move_{"move", move_value_};
  RTC::InPort<DroneControl::TimedMove> move_result_{"move_result", move_response_};
  RTC::OutPort<DroneControl::TimedLand> land_{"land", land_value_};
  RTC::InPort<DroneControl::TimedLand> land_result_{"land_result", land_response_};
  std::array<double, 2> axes_{};
  std::optional<Clock::time_point> input_time_;
  Clock::time_point request_time_{};
  Command pending_{Command::none};
  bool airborne_{};
};

void register_adapter(RTC::Manager* manager)
{
  const char* spec[] = {
      "implementation_id", "DroneJoystickAdapter",
      "type_name", "DroneJoystickAdapter",
      "category", "example",
      "max_instance", "1",
      "language", "C++",
      ""};
  coil::Properties properties(spec);
  manager->registerFactory(properties, RTC::Create<Adapter>, RTC::Delete<Adapter>);
  manager->createComponent("DroneJoystickAdapter");
}
}

int main(int argc, char** argv)
{
  auto* manager = RTC::Manager::init(argc, argv);
  manager->setModuleInitProc(register_adapter);
  manager->activateManager();
  manager->runManager();
  return 0;
}
