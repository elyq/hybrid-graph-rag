class DetectFloorItemsAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        floor_location: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            NavigateActionDescription(target_location=floor_location).resolve().perform()
            ScanMotion().resolve().perform()
            detected_items = DetectObjectsMotion().resolve().perform()
            return detected_items

        def to_sql(self) -> ORMDetectFloorItemsAction:
            return ORMDetectFloorItemsAction(
                floor_location=self.floor_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, floor_description: ObjectDesignatorDescription, resolver=None):
        super(DetectFloorItemsAction, self).__init__(resolver)
        self.floor_description = floor_description

    def ground(self) -> Action:
        return self.Action(self.floor_description.resolve())

    def __iter__(self):
        yield self.floor_description