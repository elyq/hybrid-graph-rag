class setgripperAction(ActionDesignatorDescription):
    """ActionDesignator to set the gripper to a specified state."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        state: str  # e.g., "open" or "closed"

        @with_tree
        def perform(self) -> Any:
            # Use the appropriate motion class to set the gripper state
            if self.state == "open":
                return OpenGripperMotion(gripper=self.gripper).resolve().perform()
            elif self.state == "closed":
                return CloseGripperMotion(gripper=self.gripper).resolve().perform()
            else:
                raise ValueError(f"Unknown gripper state: {self.state}")

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper=self.gripper,
                state=self.state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper: str, state: str, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper = gripper
        self.state = state

    def ground(self) -> Action:
        return self.Action(
            gripper=self.gripper,
            state=self.state,
        )

    def __iter__(self):
        yield self.gripper
        yield self.state