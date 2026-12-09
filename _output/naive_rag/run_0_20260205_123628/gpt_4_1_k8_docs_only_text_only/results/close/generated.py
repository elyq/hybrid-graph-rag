class closeAction(ActionDesignatorDescription):
    """Description of the action to close a door."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        door: Any

        @with_tree
        def perform(self) -> Any:
            # Move to the door handle, grasp it, and close the door
            MoveTCPMotion(target=self.door.handle_pose).resolve().perform()
            GraspMotion(object=self.door.handle).resolve().perform()
            ClosingMotion(door=self.door).resolve().perform()
            UngraspMotion(object=self.door.handle).resolve().perform()

        def to_sql(self) -> ORMcloseAction:
            return ORMcloseAction(
                door=self.door,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, door, resolver=None):
        super(closeAction, self).__init__(resolver)
        self.door = door

    def ground(self) -> Action:
        return self.Action(self.door.resolve())

    def __iter__(self):
        yield self.door