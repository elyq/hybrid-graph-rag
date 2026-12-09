class setgripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        gripper_state: str

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes
            if self.gripper_state == "open":
                OpenGripperMotion().resolve().perform()
            elif self.gripper_state == "close":
                CloseGripperMotion().resolve().perform()
            else:
                raise ValueError("Invalid gripper state")

        def to_sql(self) -> ORMsetgripperAction:
            # Convert action to ORM representation
            return ORMsetgripperAction(
                gripper_state=self.gripper_state,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper_state: str, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_state = gripper_state

    def ground(self) -> Action:
        return self.Action(self.gripper_state.resolve())

    def __iter__(self):
        yield self.gripper_state