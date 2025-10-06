import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  Alert,
  TextInput,
  Modal,
  ScrollView,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Audio } from 'expo-av';
import { Ionicons } from '@expo/vector-icons';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as FileSystem from 'expo-file-system';

const API_URL = process.env.EXPO_PUBLIC_BACKEND_URL || 'https://0a8b8119-4dab-4616-a16a-9771cfe927e5.preview.emergentagent.com';

export default function RecordScreen() {
  const [recording, setRecording] = useState<Audio.Recording | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [meetingTitle, setMeetingTitle] = useState('');
  const [audioUri, setAudioUri] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  useEffect(() => {
    requestPermissions();
  }, []);

  const requestPermissions = async () => {
    try {
      const { status } = await Audio.requestPermissionsAsync();
      if (status !== 'granted') {
        Alert.alert(
          'Permission Required',
          'This app needs microphone access to record meetings.'
        );
      }
    } catch (error) {
      console.error('Error requesting permissions:', error);
    }
  };

  const startRecording = async () => {
    try {
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });

      const { recording } = await Audio.Recording.createAsync(
        Audio.RecordingOptionsPresets.HIGH_QUALITY
      );

      setRecording(recording);
      setIsRecording(true);
      setRecordingDuration(0);

      // Update duration every second
      const interval = setInterval(() => {
        setRecordingDuration((prev) => prev + 1);
      }, 1000);

      recording._finalDurationMillis = 0; // Initialize
      (recording as any).durationInterval = interval;
    } catch (error) {
      console.error('Error starting recording:', error);
      Alert.alert('Error', 'Failed to start recording');
    }
  };

  const stopRecording = async () => {
    if (!recording) return;

    try {
      clearInterval((recording as any).durationInterval);
      await recording.stopAndUnloadAsync();
      const uri = recording.getURI();
      
      setRecording(null);
      setIsRecording(false);
      setAudioUri(uri);
      setShowSaveModal(true);
    } catch (error) {
      console.error('Error stopping recording:', error);
      Alert.alert('Error', 'Failed to stop recording');
    }
  };

  const saveMeeting = async () => {
    if (!audioUri || !meetingTitle.trim()) {
      Alert.alert('Error', 'Please provide a meeting title');
      return;
    }

    setIsProcessing(true);

    try {
      // Convert audio to base64
      const base64Audio = await FileSystem.readAsStringAsync(audioUri, {
        encoding: FileSystem.EncodingType.Base64,
      });

      const token = await AsyncStorage.getItem('access_token');
      
      const formData = new FormData();
      formData.append('title', meetingTitle);
      formData.append('audio_data', base64Audio);
      formData.append('duration', recordingDuration.toString());

      const response = await fetch(`${API_URL}/api/meetings`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          title: meetingTitle,
          audio_data: base64Audio,
          duration: recordingDuration,
        }),
      });

      if (response.ok) {
        const meetingData = await response.json();
        
        // Process the audio immediately
        await processAudio(meetingData.id, token);
        
        Alert.alert('Success', 'Meeting saved and processing started!');
        resetState();
      } else {
        const error = await response.json();
        Alert.alert('Error', error.detail || 'Failed to save meeting');
      }
    } catch (error) {
      console.error('Error saving meeting:', error);
      Alert.alert('Error', 'Network error. Please try again.');
    } finally {
      setIsProcessing(false);
    }
  };

  const processAudio = async (meetingId: string, token: string | null) => {
    try {
      await fetch(`${API_URL}/api/meetings/${meetingId}/process`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
      });
    } catch (error) {
      console.error('Error processing audio:', error);
    }
  };

  const resetState = () => {
    setShowSaveModal(false);
    setMeetingTitle('');
    setAudioUri(null);
    setRecordingDuration(0);
  };

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const cancelRecording = () => {
    setShowSaveModal(false);
    setMeetingTitle('');
    setAudioUri(null);
    setRecordingDuration(0);
  };

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scrollContainer}>
        <View style={styles.header}>
          <Ionicons name="mic" size={40} color="#2196F3" />
          <Text style={styles.title}>Record Meeting</Text>
          <Text style={styles.subtitle}>
            Press the button below to start recording your meeting
          </Text>
        </View>

        <View style={styles.recordingContainer}>
          <View style={styles.durationContainer}>
            <Text style={styles.duration}>{formatDuration(recordingDuration)}</Text>
            <Text style={styles.durationLabel}>
              {isRecording ? 'Recording...' : 'Ready to record'}
            </Text>
          </View>

          <TouchableOpacity
            style={[
              styles.recordButton,
              isRecording && styles.recordingButton,
            ]}
            onPress={isRecording ? stopRecording : startRecording}
          >
            <Ionicons
              name={isRecording ? 'stop' : 'mic'}
              size={40}
              color="#fff"
            />
          </TouchableOpacity>

          <Text style={styles.instruction}>
            {isRecording ? 'Tap to stop recording' : 'Tap to start recording'}
          </Text>
        </View>

        <View style={styles.infoContainer}>
          <View style={styles.infoItem}>
            <Ionicons name="bulb-outline" size={24} color="#2196F3" />
            <Text style={styles.infoText}>
              Speak clearly and position your device close to the speakers
            </Text>
          </View>
          <View style={styles.infoItem}>
            <Ionicons name="time-outline" size={24} color="#2196F3" />
            <Text style={styles.infoText}>
              Recordings are processed automatically using AI
            </Text>
          </View>
          <View style={styles.infoItem}>
            <Ionicons name="language-outline" size={24} color="#2196F3" />
            <Text style={styles.infoText}>
              Summaries can be translated to multiple languages
            </Text>
          </View>
        </View>
      </ScrollView>

      {/* Save Meeting Modal */}
      <Modal
        visible={showSaveModal}
        transparent
        animationType="slide"
        onRequestClose={cancelRecording}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContainer}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Save Recording</Text>
              <TouchableOpacity
                style={styles.closeButton}
                onPress={cancelRecording}
              >
                <Ionicons name="close" size={24} color="#666" />
              </TouchableOpacity>
            </View>

            <View style={styles.modalContent}>
              <Text style={styles.modalLabel}>Meeting Title</Text>
              <TextInput
                style={styles.titleInput}
                placeholder="Enter meeting title..."
                value={meetingTitle}
                onChangeText={setMeetingTitle}
                autoFocus
                placeholderTextColor="#999"
              />

              <View style={styles.recordingInfo}>
                <Text style={styles.recordingInfoText}>
                  Duration: {formatDuration(recordingDuration)}
                </Text>
              </View>
            </View>

            <View style={styles.modalButtons}>
              <TouchableOpacity
                style={styles.cancelButton}
                onPress={cancelRecording}
              >
                <Text style={styles.cancelButtonText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.saveButton, isProcessing && styles.disabledButton]}
                onPress={saveMeeting}
                disabled={isProcessing}
              >
                <Text style={styles.saveButtonText}>
                  {isProcessing ? 'Saving...' : 'Save & Process'}
                </Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  scrollContainer: {
    flexGrow: 1,
    padding: 20,
  },
  header: {
    alignItems: 'center',
    marginBottom: 40,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#333',
    marginTop: 16,
  },
  subtitle: {
    fontSize: 16,
    color: '#666',
    textAlign: 'center',
    marginTop: 8,
    lineHeight: 24,
  },
  recordingContainer: {
    alignItems: 'center',
    marginBottom: 40,
  },
  durationContainer: {
    alignItems: 'center',
    marginBottom: 30,
  },
  duration: {
    fontSize: 48,
    fontWeight: 'bold',
    color: '#333',
  },
  durationLabel: {
    fontSize: 16,
    color: '#666',
    marginTop: 8,
  },
  recordButton: {
    width: 100,
    height: 100,
    borderRadius: 50,
    backgroundColor: '#2196F3',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 8,
  },
  recordingButton: {
    backgroundColor: '#f44336',
  },
  instruction: {
    fontSize: 16,
    color: '#666',
    textAlign: 'center',
  },
  infoContainer: {
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 20,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 2,
  },
  infoItem: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 16,
  },
  infoText: {
    flex: 1,
    marginLeft: 12,
    fontSize: 14,
    color: '#666',
    lineHeight: 20,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  modalContainer: {
    backgroundColor: '#fff',
    borderRadius: 12,
    width: '90%',
    maxWidth: 400,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 20,
    borderBottomWidth: 1,
    borderBottomColor: '#eee',
  },
  modalTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#333',
  },
  closeButton: {
    padding: 4,
  },
  modalContent: {
    padding: 20,
  },
  modalLabel: {
    fontSize: 16,
    fontWeight: '500',
    color: '#333',
    marginBottom: 8,
  },
  titleInput: {
    borderWidth: 1,
    borderColor: '#ddd',
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 16,
    fontSize: 16,
    backgroundColor: '#fafafa',
    color: '#333',
  },
  recordingInfo: {
    marginTop: 16,
    padding: 12,
    backgroundColor: '#f0f8ff',
    borderRadius: 8,
  },
  recordingInfoText: {
    fontSize: 14,
    color: '#2196F3',
    textAlign: 'center',
  },
  modalButtons: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: '#eee',
  },
  cancelButton: {
    flex: 1,
    padding: 16,
    alignItems: 'center',
  },
  cancelButtonText: {
    fontSize: 16,
    color: '#666',
  },
  saveButton: {
    flex: 1,
    padding: 16,
    alignItems: 'center',
    backgroundColor: '#2196F3',
    borderBottomRightRadius: 12,
  },
  disabledButton: {
    backgroundColor: '#ccc',
  },
  saveButtonText: {
    fontSize: 16,
    color: '#fff',
    fontWeight: '600',
  },
});