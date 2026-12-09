# Node: generate_orientation
# ID: generate_orientation_bbb33398
# Score: 0.6819420471873869
# Source: framework

def generate_orientation(position: List[float], origin: Pose) -> List[float]:
    angle = np.arctan2(position[1]-origin.position.y, position[0]-origin.position.x) + np.pi
    quaternion = list(tf.transformations.quaternion_from_euler(0, 0, angle, axes="sxyz"))
    return quaternion