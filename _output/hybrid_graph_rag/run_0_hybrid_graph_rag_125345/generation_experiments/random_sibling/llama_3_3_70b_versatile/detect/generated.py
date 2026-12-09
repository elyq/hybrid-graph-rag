# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: OpenAction
# Valid: True

class DetectAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be detected
        """
        object_type: str
        """
        Type of object that should be detected
        """
        camera: str
        """
        Camera that should be used for detection
        """
        @with_tree
        def perform(self) -> Any:
            DetectMotion(self.object_designator, self.camera).resolve().perform()
        def to_sql(self) -> Base:
            raise NotImplementedError("DetectAction must implement to_sql method")
        def insert(self, session: sqlalchemy.orm.session.Session, detection_result: Detect, *args, **kwargs) -> DetectAction:
            raise NotImplementedError()

    def __init__(self, object_designator_description: ObjectPart, sensors: List[str], resolver=None):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.sensors: List[str] = sensors

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), "object_type", "camera")