package com.moveout.app.pose

import org.json.JSONArray
import org.json.JSONObject

// El formato del JSON debe coincidir con nativePoseDetector.ts.
class PoseEventEmitter(private val send: (eventName: String, payloadJson: String) -> Unit) {

    private var lastStatus: PoseStatus? = null
    private var lastFrameSentMs = 0L

    fun status(status: PoseStatus) {
        if (status == lastStatus) return
        lastStatus = status
        emit(JSONObject().put("type", "status").put("status", status.name))
    }

    // Se limita para no saturar el puente con JavaScript.
    fun frame(landmarks: List<PoseLandmark>, nowMs: Long) {
        if (nowMs - lastFrameSentMs < FRAME_INTERVAL_MS) return
        lastFrameSentMs = nowMs
        emit(JSONObject().put("type", "frame").put("landmarks", toJson(landmarks)))
    }

    fun reset() {
        lastStatus = null
    }

    private fun emit(message: JSONObject) = send(EVENT_NAME, message.toString())

    private fun toJson(landmarks: List<PoseLandmark>) = JSONArray(
        landmarks.map {
            JSONObject()
                .put("x", it.x.toDouble())
                .put("y", it.y.toDouble())
                .put("z", it.z.toDouble())
                .put("visibility", it.visibility.toDouble())
        },
    )

    private companion object {
        const val EVENT_NAME = "moveout:pose"
        const val FRAME_INTERVAL_MS = 100L
    }
}
