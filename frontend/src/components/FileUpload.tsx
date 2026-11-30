import React, { useCallback, useRef, useState } from 'react';
import { Upload, FileArchive, X } from 'lucide-react';

interface FileUploadProps {
  onFileSelect: (file: File) => void;
  accept?: string;
  maxSizeMB?: number;
}

export const FileUpload: React.FC<FileUploadProps> = ({
  onFileSelect,
  accept = '.zip',
  maxSizeMB = 50,
}) => {
  const [dragOver, setDragOver] = useState(false);
  const [selected, setSelected] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const validate = (file: File): boolean => {
    if (!file.name.endsWith('.zip')) {
      setError('Only ZIP files are supported.');
      return false;
    }
    if (file.size > maxSizeMB * 1024 * 1024) {
      setError(`File size must be less than ${maxSizeMB}MB.`);
      return false;
    }
    return true;
  };

  const handleFile = useCallback(
    (file: File) => {
      setError(null);
      if (!validate(file)) return;
      setSelected(file);
      onFileSelect(file);
    },
    [onFileSelect, maxSizeMB]
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const file = e.dataTransfer.files[0];
      if (file) handleFile(file);
    },
    [handleFile]
  );

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  };

  const clear = () => {
    setSelected(null);
    setError(null);
    if (inputRef.current) inputRef.current.value = '';
  };

  return (
    <div>
      {!selected ? (
        <div
          className={`upload-zone ${dragOver ? 'drag-over' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
        >
          <Upload size={40} strokeWidth={1.5} />
          <h3>Drop your ZIP file here</h3>
          <p>or click to browse — max {maxSizeMB}MB</p>
          <p style={{ marginTop: 8, fontSize: 12 }}>Supports: .zip archives of your project</p>
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            style={{ display: 'none' }}
            onChange={onInputChange}
          />
        </div>
      ) : (
        <div className="file-selected">
          <FileArchive size={28} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="file-selected-name">{selected.name}</div>
            <div className="file-selected-size">{(selected.size / 1024 / 1024).toFixed(2)} MB</div>
          </div>
          <button
            onClick={clear}
            style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 4 }}
            aria-label="Remove file"
          >
            <X size={18} />
          </button>
        </div>
      )}
      {error && (
        <p style={{ color: '#c00', fontFamily: 'var(--font-mono)', fontSize: 12, marginTop: 8 }}>
          {error}
        </p>
      )}
    </div>
  );
};
