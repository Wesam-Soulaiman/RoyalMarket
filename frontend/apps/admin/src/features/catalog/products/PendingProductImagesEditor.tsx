import ArrowDownwardRoundedIcon from '@mui/icons-material/ArrowDownwardRounded';
import ArrowUpwardRoundedIcon from '@mui/icons-material/ArrowUpwardRounded';
import CloudUploadRoundedIcon from '@mui/icons-material/CloudUploadRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import StarOutlineRoundedIcon from '@mui/icons-material/StarOutlineRounded';
import StarRoundedIcon from '@mui/icons-material/StarRounded';
import {
  Alert,
  Box,
  Chip,
  Grid,
  IconButton,
  Paper,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { useEffect, useMemo } from 'react';
import { type FileRejection, useDropzone } from 'react-dropzone';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import {
  maxProductImageBytes,
  productImageFileError,
} from '@/features/catalog/products/productImages';

interface PendingProductImagesEditorProps {
  files: File[];
  onChange: (files: File[]) => void;
  disabled?: boolean;
  retryMode?: boolean;
}

export function PendingProductImagesEditor({
  files,
  onChange,
  disabled = false,
  retryMode = false,
}: PendingProductImagesEditorProps) {
  const { t } = useTranslation('products');
  const previews = useMemo(
    () => files.map((file) => ({ file, url: URL.createObjectURL(file) })),
    [files],
  );

  useEffect(
    () => () => {
      previews.forEach(({ url }) => URL.revokeObjectURL(url));
    },
    [previews],
  );

  const addFiles = (acceptedFiles: File[]) => {
    const fileError = productImageFileError(acceptedFiles);
    if (fileError) {
      toast.error(t(`images.${fileError}`));
      return;
    }
    const existing = new Set(files.map(fileIdentity));
    const newFiles = acceptedFiles.filter((file) => !existing.has(fileIdentity(file)));
    if (newFiles.length > 0) onChange([...files, ...newFiles]);
  };

  const rejectFiles = (rejections: FileRejection[]) => {
    const hasOversizedFile = rejections.some(({ errors }) =>
      errors.some(({ code }) => code === 'file-too-large'),
    );
    toast.error(t(hasOversizedFile ? 'images.tooLarge' : 'images.invalidType'));
  };

  const { getInputProps, getRootProps, isDragAccept, isDragActive, isDragReject } = useDropzone({
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp'],
    },
    disabled,
    maxSize: maxProductImageBytes,
    multiple: true,
    onDropAccepted: addFiles,
    onDropRejected: rejectFiles,
  });

  const moveFile = (currentIndex: number, nextIndex: number) => {
    if (nextIndex < 0 || nextIndex >= files.length) return;
    const reordered = [...files];
    const [moved] = reordered.splice(currentIndex, 1);
    if (!moved) return;
    reordered.splice(nextIndex, 0, moved);
    onChange(reordered);
  };

  const makePrimary = (index: number) => {
    const selected = files[index];
    if (!selected || index === 0) return;
    onChange([selected, ...files.filter((_file, fileIndex) => fileIndex !== index)]);
  };

  return (
    <Stack spacing={2}>
      <Box>
        <Typography variant="h6">
          {t(retryMode ? 'images.pendingTitle' : 'images.title')}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {t(retryMode ? 'images.retryDescription' : 'images.draftDescription')}
        </Typography>
      </Box>

      <Paper
        {...getRootProps({ role: 'button', 'aria-label': t('images.dropzoneAria') })}
        variant="outlined"
        sx={(theme) => {
          const activeColor = isDragReject ? theme.palette.error.main : theme.palette.primary.main;
          return {
            overflow: 'hidden',
            borderStyle: 'dashed',
            borderWidth: 2,
            borderColor: isDragActive ? activeColor : theme.palette.divider,
            bgcolor: isDragActive
              ? alpha(activeColor, 0.07)
              : alpha(theme.palette.primary.main, 0.02),
            cursor: disabled ? 'not-allowed' : 'pointer',
            opacity: disabled ? 0.72 : 1,
            transition: theme.transitions.create(
              ['border-color', 'background-color', 'box-shadow', 'transform'],
              { duration: theme.transitions.duration.shorter },
            ),
            transform: isDragAccept ? 'translateY(-2px)' : 'none',
            boxShadow: isDragAccept
              ? `0 12px 32px ${alpha(theme.palette.primary.main, 0.12)}`
              : 'none',
            '&:hover': disabled
              ? undefined
              : {
                  borderColor: theme.palette.primary.main,
                  bgcolor: alpha(theme.palette.primary.main, 0.05),
                },
            '&:focus-visible': {
              outline: `3px solid ${alpha(theme.palette.primary.main, 0.28)}`,
              outlineOffset: 3,
            },
          };
        }}
      >
        <input {...getInputProps()} />
        <Stack
          spacing={1.25}
          sx={{ minHeight: 190, px: 3, py: 3, alignItems: 'center', justifyContent: 'center' }}
        >
          <Box
            sx={(theme) => ({
              width: 62,
              height: 62,
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              color: isDragReject ? 'error.main' : 'primary.main',
              bgcolor: alpha(
                isDragReject ? theme.palette.error.main : theme.palette.primary.main,
                0.1,
              ),
            })}
          >
            <CloudUploadRoundedIcon sx={{ fontSize: 36 }} />
          </Box>
          <Box sx={{ textAlign: 'center' }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
              {isDragReject
                ? t('images.dragReject')
                : isDragAccept
                  ? t('images.dragAccept')
                  : t('images.dragTitle')}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {t('images.dragSubtitle')}
            </Typography>
          </Box>
          <Chip color="primary" label={t('images.browse')} />
          <Typography variant="caption" color="text.secondary">
            {t('images.formats')}
          </Typography>
        </Stack>
      </Paper>

      {files.length === 0 ? (
        <Alert severity="info">{t('images.pendingEmpty')}</Alert>
      ) : (
        <Alert severity={retryMode ? 'warning' : 'success'}>
          {t(retryMode ? 'images.retryHint' : 'images.pendingHint', { count: files.length })}
        </Alert>
      )}

      <Grid container spacing={1.5}>
        {previews.map(({ file, url }, index) => (
          <Grid key={fileIdentity(file)} size={{ xs: 12, sm: 6, md: 4 }}>
            <Paper variant="outlined" sx={{ overflow: 'hidden', height: '100%' }}>
              <Box
                sx={{
                  position: 'relative',
                  aspectRatio: '4 / 3',
                  bgcolor: 'action.hover',
                  overflow: 'hidden',
                }}
              >
                <Box
                  component="img"
                  src={url}
                  alt={file.name}
                  sx={{ width: '100%', height: '100%', objectFit: 'contain' }}
                />
                {index === 0 ? (
                  <Chip
                    size="small"
                    color="primary"
                    label={t('images.primary')}
                    sx={{ position: 'absolute', insetInlineStart: 8, top: 8 }}
                  />
                ) : null}
              </Box>
              <Stack spacing={1} sx={{ p: 1.25 }}>
                <Typography variant="body2" noWrap title={file.name}>
                  {file.name}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {t('images.pendingFileSize', { size: formatFileSize(file.size) })}
                </Typography>
                <Stack direction="row" spacing={0.25} sx={{ justifyContent: 'space-between' }}>
                  <Stack direction="row" spacing={0.25}>
                    <Tooltip title={t('images.moveEarlier')}>
                      <span>
                        <IconButton
                          size="small"
                          disabled={disabled || index === 0}
                          onClick={() => moveFile(index, index - 1)}
                        >
                          <ArrowUpwardRoundedIcon fontSize="small" />
                        </IconButton>
                      </span>
                    </Tooltip>
                    <Tooltip title={t('images.moveLater')}>
                      <span>
                        <IconButton
                          size="small"
                          disabled={disabled || index === files.length - 1}
                          onClick={() => moveFile(index, index + 1)}
                        >
                          <ArrowDownwardRoundedIcon fontSize="small" />
                        </IconButton>
                      </span>
                    </Tooltip>
                  </Stack>
                  <Stack direction="row" spacing={0.25}>
                    <Tooltip title={t(index === 0 ? 'images.primary' : 'images.setPrimary')}>
                      <span>
                        <IconButton
                          size="small"
                          color={index === 0 ? 'primary' : 'default'}
                          disabled={disabled || index === 0}
                          onClick={() => makePrimary(index)}
                        >
                          {index === 0 ? (
                            <StarRoundedIcon fontSize="small" />
                          ) : (
                            <StarOutlineRoundedIcon fontSize="small" />
                          )}
                        </IconButton>
                      </span>
                    </Tooltip>
                    <Tooltip title={t('images.removePending')}>
                      <span>
                        <IconButton
                          size="small"
                          color="error"
                          disabled={disabled}
                          onClick={() => onChange(files.filter((_file, item) => item !== index))}
                        >
                          <DeleteOutlineRoundedIcon fontSize="small" />
                        </IconButton>
                      </span>
                    </Tooltip>
                  </Stack>
                </Stack>
              </Stack>
            </Paper>
          </Grid>
        ))}
      </Grid>
    </Stack>
  );
}

function fileIdentity(file: File) {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

function formatFileSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
