class setgripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        gripper_position: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            SetGripperMotion(gripper_position=self.gripper_position).resolve().perform()
            pass

        def to_sql(self) -> ORMsetgripperAction:
            # TODO
            return ORMsetgripperAction(
                gripper_position=self.gripper_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            session.add(self.to_sql())
            session.commit()


    def __init__(self, gripper_position: float, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_position = gripper_position

    def ground(self) -> Action:
        return self.Action(self.gripper_position)

    def __iter__(self):
         yield self.gripper_position