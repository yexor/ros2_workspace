#include <gazebo/gazebo.hh>
#include <gazebo/physics/physics.hh>
#include <gazebo/rendering/rendering.hh>
#include <gazebo/common/Events.hh>
#include <gazebo/common/Time.hh>
#include <sdf/sdf.hh>
#include <ignition/math/Color.hh>
#include <sstream>
#include <string>
#include <vector>
#include <algorithm>  // for trim

namespace gazebo {
  class TrafficLightPlugin : public ModelPlugin {
  public:
    void Load(physics::ModelPtr model, sdf::ElementPtr sdf) override {
      gzmsg << "[TrafficLightPlugin] Load() called for model: "
            << model->GetName() << "\n";

      std::string modelName = sdf->Get<std::string>("model_name");
      if (modelName != model->GetName())
        return;

      std::string vnames = sdf->Get<std::string>("visual_names");
      std::stringstream ss(vnames);
      std::string name;
      while (std::getline(ss, name, ',')) {
        auto start = name.find_first_not_of(" \t");
        auto end = name.find_last_not_of(" \t");
        if (start != std::string::npos && end != std::string::npos)
          name = name.substr(start, end - start + 1);
        this->lightNames.push_back(name);
      }

      this->model = model;
      this->world = model->GetWorld();

      // Set durations
      this->redDuration    = 30.0;
      this->yellowDuration = 2.0;
      this->greenDuration  = 15.0;

      this->currentIdx = 0;
      this->initialized = false;

      this->updateConnection = event::Events::ConnectWorldUpdateBegin(
        std::bind(&TrafficLightPlugin::OnUpdate, this));
    }

    void OnUpdate() {
      auto now = this->world->SimTime();
      if (!this->initialized) {
        // First update: hide all except first
        for (size_t i = 0; i < this->lightNames.size(); ++i) {
          SetVisible(this->lightNames[i], i == this->currentIdx);
        }
        this->lastSwitch = now;
        this->initialized = true;
        gzmsg << "[TrafficLightPlugin] Initial visuals set at "
              << now.Double() << "s\n";
        return;
      }

      const std::string &currentLight = this->lightNames[this->currentIdx];
      double duration = this->redDuration;
      if (currentLight == "yellow") duration = this->yellowDuration;
      else if (currentLight == "green") duration = this->greenDuration;

      double elapsed = (now - this->lastSwitch).Double();
      gzmsg << "[TrafficLightPlugin] currentLight=" << currentLight
            << " duration=" << duration
            << " elapsed=" << elapsed << "\n";

      if (elapsed >= duration) {
        SetVisible(currentLight, false);
        this->currentIdx = (this->currentIdx + 1) % this->lightNames.size();
        SetVisible(this->lightNames[this->currentIdx], true);
        this->lastSwitch = now;
        gzmsg << "[TrafficLightPlugin] Switched to "
              << this->lightNames[this->currentIdx]
              << " at " << now.Double() << "s\n";
      }
    }

    void SetVisible(const std::string &visName, bool visible) {
      auto vis = rendering::get_scene()
                     ->GetVisual(this->model->GetName() + "::link::" + visName);
      if (vis) vis->SetVisible(visible);
      else gzerr << "[TrafficLightPlugin] Visual NOT FOUND: "
                << this->model->GetName() << "::link::" << visName << "\n";
    }

  private:
    physics::ModelPtr model;
    physics::WorldPtr world;
    event::ConnectionPtr updateConnection;
    gazebo::common::Time lastSwitch;
    std::vector<std::string> lightNames;
    size_t currentIdx{0};
    bool initialized{false};
    double redDuration;
    double yellowDuration;
    double greenDuration;
  };

  GZ_REGISTER_MODEL_PLUGIN(TrafficLightPlugin)
}

