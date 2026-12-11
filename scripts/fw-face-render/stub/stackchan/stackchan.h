#pragma once
namespace stackchan::avatar { class Avatar; }
namespace stackchan {
class StackChan {
public:
    explicit StackChan(avatar::Avatar* value = nullptr) : value_(value) {}
    bool hasAvatar() const { return value_ != nullptr; }
    avatar::Avatar& avatar() const { return *value_; }
    void setAvatar(avatar::Avatar* value) { value_ = value; }
private:
    avatar::Avatar* value_;
};
}
stackchan::StackChan& GetStackChan();
