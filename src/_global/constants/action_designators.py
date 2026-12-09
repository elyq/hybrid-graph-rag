from enum import Enum


class ActionDesignatorType(Enum):
    """Enumeration of action designator types.

    Should match all ActionDesignator classes defined in the input.
    -> (all classes (#13) implementing a valid `perform` method )
    """

    MOVE_TORSO = "MoveTorso"
    SET_GRIPPER = "SetGripper"
    PARK_ARMS = "ParkArms"
    PLACE = "Place"
    CLOSE = "Close"
    PICK_UP = "PickUp"
    TRANSPORT = "Transport"
    NAVIGATE = "Navigate"
    LOOK_AT = "LookAt"
    DETECT = "Detect"
    OPEN = "Open"
    CUTTING = "Cutting"
    MIXING = "Mixing"

    @classmethod
    def from_class_name(cls, class_name: str):
        """Return the ActionDesignatorType corresponding to the given class name."""
        for ad in ActionDesignatorType:
            if ad.class_name() == class_name:
                return ad
        raise ValueError(f"Unknown ActionDesignatorType class name: {class_name}")

    @classmethod
    def list(cls):
        """Return a list of all action designator types."""
        return [ad.class_name() for ad in cls]

    @classmethod
    def list_classnames(cls):
        """Return a list of all action designator types."""
        return [ad.class_name() for ad in cls]

    def lower(self) -> str:
        """Return the name of the action designator type in lowercase."""
        return self.value.lower()

    def class_name(self) -> str:
        """Return the class name of the action designator type."""
        return f"{self.value}Action"

    @staticmethod
    def all_user_prompts() -> dict[str, str]:
        """Return a dictionary of all action designator types and their user prompts."""
        return {
            ActionDesignatorType.MOVE_TORSO.class_name(): "Please move your torso a bit down.",
            ActionDesignatorType.SET_GRIPPER.class_name(): "Please set your gripper like this.",
            ActionDesignatorType.PARK_ARMS.class_name(): "Please park your arms.",
            ActionDesignatorType.PLACE.class_name(): "Please place the object on the table.",
            ActionDesignatorType.CLOSE.class_name(): "Please close the door.",
            ActionDesignatorType.OPEN.class_name(): "Please open that container.",
            ActionDesignatorType.PICK_UP.class_name(): "Please pick up this object.",
            ActionDesignatorType.TRANSPORT.class_name(): "Please transport this box over here.",
            ActionDesignatorType.NAVIGATE.class_name(): "Please navigate to the end of the hallway.",
            ActionDesignatorType.LOOK_AT.class_name(): "Please look at that object.",
            ActionDesignatorType.DETECT.class_name(): "Please detect any items on the floor.",
            ActionDesignatorType.CUTTING.class_name(): "Please cut this fruit.",
            ActionDesignatorType.MIXING.class_name(): "Please mix these ingredients.",
        }

    def simple_user_prompt(self) -> str:
        """Return a simple user prompt for the action designator type."""

        return self.all_user_prompts().get(
            self.class_name(), "REPLY NOW WITH **CRITICAL ERROR - INVALID PROMPT!**"
        )
