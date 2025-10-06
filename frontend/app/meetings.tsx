import React, { useState, useEffect, useCallback } from 'react';
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  Alert,
  RefreshControl,
  Modal,
  ScrollView,
  Share,
  Linking,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as MailComposer from 'expo-mail-composer';

const API_URL = process.env.EXPO_PUBLIC_BACKEND_URL || 'https://0a8b8119-4dab-4616-a16a-9771cfe927e5.preview.emergentagent.com';

interface Meeting {
  id: string;
  title: string;
  duration: number;
  transcript?: string;
  summary?: string;
  action_items?: string[];
  translated_summaries?: { [key: string]: string };
  created_at: string;
  processed: boolean;
}

export default function MeetingsScreen() {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [selectedMeeting, setSelectedMeeting] = useState<Meeting | null>(null);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [showTranslateModal, setShowTranslateModal] = useState(false);
  const [isTranslating, setIsTranslating] = useState(false);

  const languages = [
    { code: 'es', name: 'Spanish' },
    { code: 'fr', name: 'French' },
    { code: 'de', name: 'German' },
    { code: 'it', name: 'Italian' },
    { code: 'pt', name: 'Portuguese' },
    { code: 'ru', name: 'Russian' },
    { code: 'ja', name: 'Japanese' },
    { code: 'ko', name: 'Korean' },
    { code: 'zh', name: 'Chinese' },
    { code: 'ar', name: 'Arabic' },
  ];

  useEffect(() => {
    fetchMeetings();
  }, []);

  const fetchMeetings = async () => {
    try {
      const token = await AsyncStorage.getItem('access_token');
      const response = await fetch(`${API_URL}/api/meetings`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const data = await response.json();
        setMeetings(data);
      } else {
        Alert.alert('Error', 'Failed to fetch meetings');
      }
    } catch (error) {
      console.error('Error fetching meetings:', error);
      Alert.alert('Error', 'Network error');
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  const onRefresh = useCallback(() => {
    setIsRefreshing(true);
    fetchMeetings();
  }, []);

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const deleteMeeting = async (meetingId: string) => {
    Alert.alert(
      'Delete Meeting',
      'Are you sure you want to delete this meeting?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: async () => {
            try {
              const token = await AsyncStorage.getItem('access_token');
              const response = await fetch(`${API_URL}/api/meetings/${meetingId}`, {
                method: 'DELETE',
                headers: {
                  'Authorization': `Bearer ${token}`,
                },
              });

              if (response.ok) {
                setMeetings(meetings.filter(m => m.id !== meetingId));
                Alert.alert('Success', 'Meeting deleted');
              } else {
                Alert.alert('Error', 'Failed to delete meeting');
              }
            } catch (error) {
              Alert.alert('Error', 'Network error');
            }
          },
        },
      ]
    );
  };

  const translateSummary = async (languageCode: string, languageName: string) => {
    if (!selectedMeeting) return;

    setIsTranslating(true);
    try {
      const token = await AsyncStorage.getItem('access_token');
      const response = await fetch(`${API_URL}/api/meetings/${selectedMeeting.id}/translate`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          target_language: languageName,
          language_code: languageCode,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        Alert.alert('Translation Complete', `Summary translated to ${languageName}`);
        
        // Update the meeting with translation
        const updatedMeeting = {
          ...selectedMeeting,
          translated_summaries: {
            ...selectedMeeting.translated_summaries,
            [languageCode]: data.translated_text,
          },
        };
        setSelectedMeeting(updatedMeeting);
        
        // Update meetings list
        setMeetings(meetings.map(m => m.id === selectedMeeting.id ? updatedMeeting : m));
      } else {
        Alert.alert('Error', 'Translation failed');
      }
    } catch (error) {
      Alert.alert('Error', 'Network error');
    } finally {
      setIsTranslating(false);
      setShowTranslateModal(false);
    }
  };

  const shareMeeting = async (meeting: Meeting) => {
    const shareText = `Meeting: ${meeting.title}\n\nDate: ${formatDate(meeting.created_at)}\nDuration: ${formatDuration(meeting.duration)}\n\n${meeting.summary || 'Processing...'}`;
    
    try {
      await Share.share({
        message: shareText,
        title: meeting.title,
      });
    } catch (error) {
      console.error('Error sharing:', error);
    }
  };

  const shareViaEmail = async (meeting: Meeting) => {
    const isAvailable = await MailComposer.isAvailableAsync();
    if (!isAvailable) {
      Alert.alert('Error', 'Email is not available on this device');
      return;
    }

    const emailBody = `Meeting: ${meeting.title}\n\nDate: ${formatDate(meeting.created_at)}\nDuration: ${formatDuration(meeting.duration)}\n\nSummary:\n${meeting.summary || 'Still processing...'}\n\nAction Items:\n${meeting.action_items?.map(item => `• ${item}`).join('\n') || 'None'}`;

    try {
      await MailComposer.composeAsync({
        subject: `Meeting Notes: ${meeting.title}`,
        body: emailBody,
      });
    } catch (error) {
      console.error('Error sending email:', error);
    }
  };

  const shareViaWhatsApp = (meeting: Meeting) => {
    const message = `Meeting: ${meeting.title}\n\nDate: ${formatDate(meeting.created_at)}\nSummary: ${meeting.summary || 'Processing...'}`;
    const url = `whatsapp://send?text=${encodeURIComponent(message)}`;
    
    Linking.canOpenURL(url).then(supported => {
      if (supported) {
        Linking.openURL(url);
      } else {
        Alert.alert('Error', 'WhatsApp is not installed');
      }
    });
  };

  const renderMeetingItem = ({ item }: { item: Meeting }) => (
    <TouchableOpacity
      style={styles.meetingItem}
      onPress={() => {
        setSelectedMeeting(item);
        setShowDetailModal(true);
      }}
    >
      <View style={styles.meetingHeader}>
        <Text style={styles.meetingTitle} numberOfLines={1}>
          {item.title}
        </Text>
        <View style={styles.meetingActions}>
          <TouchableOpacity
            style={styles.actionButton}
            onPress={() => shareMeeting(item)}
          >
            <Ionicons name="share-outline" size={20} color="#2196F3" />
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.actionButton}
            onPress={() => deleteMeeting(item.id)}
          >
            <Ionicons name="trash-outline" size={20} color="#f44336" />
          </TouchableOpacity>
        </View>
      </View>
      
      <View style={styles.meetingInfo}>
        <Text style={styles.meetingDate}>{formatDate(item.created_at)}</Text>
        <Text style={styles.meetingDuration}>
          {formatDuration(item.duration)}
        </Text>
      </View>
      
      <View style={styles.statusContainer}>
        <View style={[
          styles.statusBadge,
          item.processed ? styles.processedBadge : styles.processingBadge
        ]}>
          <Text style={[
            styles.statusText,
            item.processed ? styles.processedText : styles.processingText
          ]}>
            {item.processed ? 'Processed' : 'Processing...'}
          </Text>
        </View>
      </View>
    </TouchableOpacity>
  );

  const renderEmptyState = () => (
    <View style={styles.emptyContainer}>
      <Ionicons name="mic-outline" size={80} color="#ccc" />
      <Text style={styles.emptyTitle}>No meetings yet</Text>
      <Text style={styles.emptySubtitle}>
        Start recording your first meeting to see it here
      </Text>
    </View>
  );

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>My Meetings</Text>
        <Text style={styles.subtitle}>
          {meetings.length} meeting{meetings.length !== 1 ? 's' : ''}
        </Text>
      </View>

      <FlatList
        data={meetings}
        renderItem={renderMeetingItem}
        keyExtractor={(item) => item.id}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} />
        }
        ListEmptyComponent={renderEmptyState}
        contentContainerStyle={meetings.length === 0 ? styles.emptyList : styles.list}
      />

      {/* Meeting Detail Modal */}
      <Modal
        visible={showDetailModal}
        transparent
        animationType="slide"
        onRequestClose={() => setShowDetailModal(false)}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContainer}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle} numberOfLines={2}>
                {selectedMeeting?.title}
              </Text>
              <TouchableOpacity
                style={styles.closeButton}
                onPress={() => setShowDetailModal(false)}
              >
                <Ionicons name="close" size={24} color="#666" />
              </TouchableOpacity>
            </View>

            <ScrollView style={styles.modalContent}>
              {selectedMeeting && (
                <>
                  <View style={styles.detailSection}>
                    <Text style={styles.detailLabel}>Date & Duration</Text>
                    <Text style={styles.detailText}>
                      {formatDate(selectedMeeting.created_at)} • {formatDuration(selectedMeeting.duration)}
                    </Text>
                  </View>

                  {selectedMeeting.summary && (
                    <View style={styles.detailSection}>
                      <Text style={styles.detailLabel}>Summary</Text>
                      <Text style={styles.detailText}>{selectedMeeting.summary}</Text>
                    </View>
                  )}

                  {selectedMeeting.action_items && selectedMeeting.action_items.length > 0 && (
                    <View style={styles.detailSection}>
                      <Text style={styles.detailLabel}>Action Items</Text>
                      {selectedMeeting.action_items.map((item, index) => (
                        <Text key={index} style={styles.actionItem}>• {item}</Text>
                      ))}
                    </View>
                  )}

                  {selectedMeeting.translated_summaries && Object.keys(selectedMeeting.translated_summaries).length > 0 && (
                    <View style={styles.detailSection}>
                      <Text style={styles.detailLabel}>Translations</Text>
                      {Object.entries(selectedMeeting.translated_summaries).map(([code, text]) => {
                        const language = languages.find(l => l.code === code);
                        return (
                          <View key={code} style={styles.translationItem}>
                            <Text style={styles.translationLanguage}>{language?.name || code}</Text>
                            <Text style={styles.translationText}>{text}</Text>
                          </View>
                        );
                      })}
                    </View>
                  )}
                </>
              )}
            </ScrollView>

            <View style={styles.modalActions}>
              <TouchableOpacity
                style={styles.modalActionButton}
                onPress={() => {
                  setShowTranslateModal(true);
                }}
                disabled={!selectedMeeting?.processed}
              >
                <Ionicons name="language" size={20} color={selectedMeeting?.processed ? "#2196F3" : "#ccc"} />
                <Text style={[styles.modalActionText, !selectedMeeting?.processed && styles.disabledText]}>Translate</Text>
              </TouchableOpacity>
              
              <TouchableOpacity
                style={styles.modalActionButton}
                onPress={() => selectedMeeting && shareViaEmail(selectedMeeting)}
              >
                <Ionicons name="mail" size={20} color="#2196F3" />
                <Text style={styles.modalActionText}>Email</Text>
              </TouchableOpacity>
              
              <TouchableOpacity
                style={styles.modalActionButton}
                onPress={() => selectedMeeting && shareViaWhatsApp(selectedMeeting)}
              >
                <Ionicons name="logo-whatsapp" size={20} color="#25D366" />
                <Text style={styles.modalActionText}>WhatsApp</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>

      {/* Translation Modal */}
      <Modal
        visible={showTranslateModal}
        transparent
        animationType="fade"
        onRequestClose={() => setShowTranslateModal(false)}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.translateModal}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Choose Language</Text>
              <TouchableOpacity
                style={styles.closeButton}
                onPress={() => setShowTranslateModal(false)}
              >
                <Ionicons name="close" size={24} color="#666" />
              </TouchableOpacity>
            </View>
            
            <ScrollView style={styles.languageList}>
              {languages.map((language) => (
                <TouchableOpacity
                  key={language.code}
                  style={styles.languageItem}
                  onPress={() => translateSummary(language.code, language.name)}
                  disabled={isTranslating}
                >
                  <Text style={styles.languageName}>{language.name}</Text>
                  {isTranslating && <Text style={styles.translatingText}>Translating...</Text>}
                </TouchableOpacity>
              ))}
            </ScrollView>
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
  header: {
    padding: 20,
    backgroundColor: '#fff',
    borderBottomWidth: 1,
    borderBottomColor: '#eee',
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#333',
  },
  subtitle: {
    fontSize: 16,
    color: '#666',
    marginTop: 4,
  },
  list: {
    padding: 16,
  },
  emptyList: {
    flexGrow: 1,
  },
  meetingItem: {
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 2,
  },
  meetingHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  meetingTitle: {
    flex: 1,
    fontSize: 18,
    fontWeight: '600',
    color: '#333',
    marginRight: 12,
  },
  meetingActions: {
    flexDirection: 'row',
  },
  actionButton: {
    padding: 8,
    marginLeft: 4,
  },
  meetingInfo: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  meetingDate: {
    fontSize: 14,
    color: '#666',
  },
  meetingDuration: {
    fontSize: 14,
    color: '#666',
  },
  statusContainer: {
    alignItems: 'flex-start',
  },
  statusBadge: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 12,
  },
  processedBadge: {
    backgroundColor: '#e8f5e8',
  },
  processingBadge: {
    backgroundColor: '#fff3cd',
  },
  statusText: {
    fontSize: 12,
    fontWeight: '500',
  },
  processedText: {
    color: '#28a745',
  },
  processingText: {
    color: '#856404',
  },
  emptyContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 40,
  },
  emptyTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#666',
    marginTop: 16,
  },
  emptySubtitle: {
    fontSize: 16,
    color: '#999',
    textAlign: 'center',
    marginTop: 8,
    lineHeight: 24,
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
    maxWidth: 500,
    maxHeight: '80%',
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    padding: 20,
    borderBottomWidth: 1,
    borderBottomColor: '#eee',
  },
  modalTitle: {
    flex: 1,
    fontSize: 20,
    fontWeight: 'bold',
    color: '#333',
    marginRight: 12,
  },
  closeButton: {
    padding: 4,
  },
  modalContent: {
    flex: 1,
    padding: 20,
  },
  detailSection: {
    marginBottom: 20,
  },
  detailLabel: {
    fontSize: 16,
    fontWeight: '600',
    color: '#333',
    marginBottom: 8,
  },
  detailText: {
    fontSize: 14,
    color: '#666',
    lineHeight: 20,
  },
  actionItem: {
    fontSize: 14,
    color: '#666',
    lineHeight: 20,
    marginBottom: 4,
  },
  translationItem: {
    marginBottom: 12,
    padding: 12,
    backgroundColor: '#f8f9fa',
    borderRadius: 8,
  },
  translationLanguage: {
    fontSize: 14,
    fontWeight: '600',
    color: '#2196F3',
    marginBottom: 4,
  },
  translationText: {
    fontSize: 14,
    color: '#666',
    lineHeight: 20,
  },
  modalActions: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: '#eee',
  },
  modalActionButton: {
    flex: 1,
    flexDirection: 'column',
    alignItems: 'center',
    padding: 16,
  },
  modalActionText: {
    fontSize: 12,
    color: '#2196F3',
    marginTop: 4,
  },
  disabledText: {
    color: '#ccc',
  },
  translateModal: {
    backgroundColor: '#fff',
    borderRadius: 12,
    width: '80%',
    maxHeight: '60%',
  },
  languageList: {
    maxHeight: 300,
  },
  languageItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#f0f0f0',
  },
  languageName: {
    fontSize: 16,
    color: '#333',
  },
  translatingText: {
    fontSize: 14,
    color: '#666',
  },
});