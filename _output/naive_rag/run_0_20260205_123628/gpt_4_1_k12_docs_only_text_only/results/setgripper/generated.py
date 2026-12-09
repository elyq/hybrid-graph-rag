class setgripperAction(ActionDesignatorDescription):
    """ActionDesignatorDescription for setting the gripper state."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        gripper_state: str  # e.g., "open" or "close"

        @with_tree
        def perform(self) -> Any:
            # Use the appropriate motion to set the gripper state
            if self.gripper_state == "open":
                OpenGripperMotion(self.arm).resolve().perform()
            elif self.gripper_state == "close":
                CloseGripperMotion(self.arm).resolve().perform()
            else:
                raise ValueError(f"Unknown gripper state: {self.gripper_state}")

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                arm=self.arm,
                gripper_state=self.gripper_state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_obj = self.to_sql()
            session.add(orm_obj)
            session.commit()
            return orm_obj

    def __init__(self, arm: Arms, gripper_state: str, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.arm = arm
        self.gripper_state = gripper_state

    def ground(self) -> Action:
        return self.Action(self.arm, self.gripper_state)

    def __iter__(self):
        yield self.arm
        yield self.gripper_state