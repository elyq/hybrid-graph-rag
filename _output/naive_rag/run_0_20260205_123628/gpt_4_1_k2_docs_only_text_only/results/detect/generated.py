class detectAction(ActionDesignatorDescription):
    """Detects items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        floor_area: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Use a perception motion to detect objects on the floor
            detected_items = DetectObjectsOnFloorMotion(area=self.floor_area).resolve().perform()
            return detected_items

        def to_sql(self) -> ORMdetectAction:
            return ORMdetectAction(
                floor_area=self.floor_area,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, floor_area: ObjectDesignatorDescription, resolver=None):
        super(detectAction, self).__init__(resolver)
        self.floor_area = floor_area

    def ground(self) -> Action:
        return self.Action(self.floor_area.resolve())

    def __iter__(self):
        yield self.floor_area