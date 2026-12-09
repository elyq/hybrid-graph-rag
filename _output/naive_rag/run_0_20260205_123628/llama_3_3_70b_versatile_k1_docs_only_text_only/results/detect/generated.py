class DetectFloorItemsAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        floor_items: List[Object]

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(pose=Pose([0, 0, 0.5])).resolve().perform()
            ScanFloorMotion().resolve().perform()
            detected_items = DetectObjectsMotion().resolve().perform()
            return detected_items

        def to_sql(self) -> ORMDetectFloorItemsAction:
            return ORMDetectFloorItemsAction(
                floor_items=self.floor_items,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, floor_items_description: List[Object], resolver=None):
        super(DetectFloorItemsAction, self).__init__(resolver)
        self.floor_items_description = floor_items_description

    def ground(self) -> Action:
        return self.Action(self.floor_items_description.resolve())

    def __iter__(self):
        yield self.floor_items_description