import { LiveKitRoom } from '@livekit/components-react'
import { useCallback, useEffect, useState } from 'react'
import {
  deleteDocument,
  getDocuments,
  getPrompt,
  getToken,
  setPrompt,
  uploadDocument,
  type DocItem,
} from './api'
import { RoomControls } from './RoomControls'

export default function App() {
  const [token, setToken] = useState<string | null>(null)
  const [serverUrl, setServerUrl] = useState<string>('')
  const [roomName, setRoomName] = useState<string>('')
  const [prompt, setPromptValue] = useState('')
  const [promptSaving, setPromptSaving] = useState(false)
  const [promptMessage, setPromptMessage] = useState<string | null>(null)
  const [docs, setDocs] = useState<DocItem[]>([])
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [connectError, setConnectError] = useState<string | null>(null)

  const loadPrompt = useCallback(async () => {
    try {
      const p = await getPrompt()
      setPromptValue(p)
    } catch (e) {
      setPromptMessage(e instanceof Error ? e.message : 'Failed to load prompt')
    }
  }, [])

  const loadDocs = useCallback(async () => {
    try {
      const list = await getDocuments()
      setDocs(list)
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    loadPrompt()
    loadDocs()
  }, [loadPrompt, loadDocs])

  const handleSavePrompt = async () => {
    setPromptSaving(true)
    setPromptMessage(null)
    try {
      await setPrompt(prompt)
      setPromptMessage('Saved.')
      setTimeout(() => setPromptMessage(null), 2000)
    } catch (e) {
      setPromptMessage(e instanceof Error ? e.message : 'Failed to save')
    } finally {
      setPromptSaving(false)
    }
  }

  const handleStartCall = async () => {
    setConnectError(null)
    try {
      const { token: t, url, room } = await getToken()
      setServerUrl(url)
      setRoomName(room)
      setToken(t)
    } catch (e) {
      setConnectError(e instanceof Error ? e.message : 'Failed to get token')
    }
  }

  const handleDisconnected = useCallback(() => {
    setToken(null)
    setServerUrl('')
    setRoomName('')
  }, [])

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadError(null)
    setUploading(true)
    try {
      await uploadDocument(file)
      await loadDocs()
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleDeleteDoc = async (docId: string) => {
    try {
      await deleteDocument(docId)
      await loadDocs()
    } catch {
      // ignore
    }
  }

  return (
    <div className="app">
      <h1>Voice RAG Agent</h1>
      <p style={{ color: '#71717a', marginBottom: '1.5rem' }}>
        Talk to the agent over WebRTC. Edit the system prompt and upload documents for RAG.
      </p>

      <section className="section">
        <h2>1. Talk to the agent</h2>
        {!token ? (
          <>
            <div className="voice-controls">
              <button type="button" onClick={handleStartCall} className="primary">
                Start call
              </button>
            </div>
            {connectError && <p className="error">{connectError}</p>}
            <p className="status">Connect to a LiveKit room and speak; the agent will answer using the knowledge base when relevant.</p>
          </>
        ) : (
          <LiveKitRoom
            token={token}
            serverUrl={serverUrl}
            connect
            audio
            onDisconnected={handleDisconnected}
            onError={(err) => setConnectError(err.message)}
            style={{ minHeight: 80 }}
          >
            <div className="voice-controls">
              <span className="status">Connected to room: {roomName}</span>
              <RoomControls onDisconnected={handleDisconnected} />
            </div>
          </LiveKitRoom>
        )}
      </section>

      <section className="section">
        <h2>2. Agent system prompt</h2>
        <div className="prompt-editor">
          <textarea
            value={prompt}
            onChange={(e) => setPromptValue(e.target.value)}
            placeholder="System prompt for the agent..."
          />
          <button type="button" onClick={handleSavePrompt} disabled={promptSaving}>
            {promptSaving ? 'Saving…' : 'Save prompt'}
          </button>
          {promptMessage && (
            <p className={promptMessage.startsWith('Saved') ? 'success' : 'error'}>{promptMessage}</p>
          )}
        </div>
      </section>

      <section className="section">
        <h2>3. Knowledge base (documents)</h2>
        <p className="status" style={{ marginBottom: '0.75rem' }}>
          Upload PDF or TXT files. The agent will use them to answer questions during the call.
        </p>
        <ul className="doc-list">
          {docs.map((d) => (
            <li key={d.doc_id}>
              <span>{d.filename}</span>
              <button type="button" onClick={() => handleDeleteDoc(d.doc_id)}>
                Delete
              </button>
            </li>
          ))}
        </ul>
        <div className="upload-area">
          <input
            type="file"
            accept=".pdf,.txt,.md"
            onChange={handleFileUpload}
            disabled={uploading}
          />
          {uploading && <span className="status"> Uploading…</span>}
          {uploadError && <p className="error">{uploadError}</p>}
        </div>
      </section>
    </div>
  )
}
