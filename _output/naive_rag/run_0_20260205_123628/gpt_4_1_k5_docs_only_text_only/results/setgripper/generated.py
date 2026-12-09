class setgripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper state."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_state: str  # e.g., "open" or "close"

        @with_tree
        def perform(self) -> Any:
            # Call the appropriate motion to set the gripper state
            if self.gripper_state == "open":
                return OpenGripperMotion().resolve().perform()
            elif self.gripper_state == "close":
                return CloseGripperMotion().resolve().perform()
            else:
                raise ValueError(f"Unknown gripper state: {self.gripper_state}")

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper_state=self.gripper_state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper_state: str, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_state = gripper_state

    def ground(self) -> Action:
        return self.Action(self.gripper_state)

    def __iter__(self):
        yield self.gripper_state