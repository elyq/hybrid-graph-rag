# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: CloseAction
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be placed
        """
        target_location: LocationDesignator
        """
        Location designator describing where the object should be placed
        """
        arm: str
        """
        Arm that should be used for placing
        """
        def perform(self) -> Any:
            MoveTCPMotion(
                self.target_location, self.arm
            ).resolve().perform()
            OpeningMotion(self.object_designator, self.arm).resolve().perform()
        def to_sql(self) -> Base:
            return Place(
                id=self.id,
                object_id=self.object.id if self.object else None,
                target_location=self.target_location,
                timestamp=self.timestamp,
                status=self.status
            )
        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()
    def __init__(
        self, object_designator_description: ObjectPart, target_location: Location, arms: List[str], resolver=None
    ):
        super(PlaceAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.target_location: Location = target_location
        self.arms: List[str] = arms
    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.target_location.resolve(), self.arms[0])